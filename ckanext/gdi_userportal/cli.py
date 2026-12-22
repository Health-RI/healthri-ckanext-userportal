# SPDX-FileCopyrightText: 2024 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
CLI commands for GDI User Portal CKAN extension.
"""

import click
import json
import logging
import os
from datetime import datetime

log = logging.getLogger(__name__)


@click.group()
def gdi_userportal():
    """GDI User Portal management commands."""
    pass


@gdi_userportal.group()
def translations():
    """Term translation migration commands."""
    pass


@translations.command("migrate")
@click.option("--target", "-t", default=None, help="Target migration version")
@click.option("--force", "-f", is_flag=True, help="Force re-apply all migrations")
def migrate(target, force):
    """Run pending term translation migrations."""
    from ckanext.gdi_userportal.migrations import run_migrations
    
    click.echo("Running term translation migrations...")
    
    try:
        results = run_migrations(target_version=target, force=force)
        
        if results["applied"]:
            click.echo(click.style(f"\n✓ Applied {len(results['applied'])} migration(s):", fg="green"))
            for version in results["applied"]:
                click.echo(f"  - {version}")
            click.echo(f"\nTotal translations added/updated: {results['total_translations']}")
        
        if results["skipped"]:
            click.echo(click.style(f"\n⊘ Skipped {len(results['skipped'])} already applied migration(s)", fg="yellow"))
        
        if results["errors"]:
            click.echo(click.style(f"\n✗ Errors in {len(results['errors'])} migration(s):", fg="red"))
            for error in results["errors"]:
                click.echo(f"  - {error['version']}: {error['error']}")
        
        if not results["applied"] and not results["errors"]:
            click.echo(click.style("\n✓ All migrations already applied. Database is up to date.", fg="green"))
            
    except Exception as e:
        click.echo(click.style(f"\n✗ Migration failed: {e}", fg="red"))
        raise click.Abort()


@translations.command("import")
@click.argument("csv_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--dry-run", is_flag=True, help="Check the file and say what would be written, write nothing")
def import_translations(csv_file, dry_run):
    """Add or update the labels of terms from a CSV file (term,term_translation,lang_code).

    The labels of terms that have none, such as SNOMED CT concepts, come from a file somebody maintains: one row per
    term and language. An existing label of the same term and language is replaced, nothing is deleted. The labels
    reach the search when the datasets are indexed again (ckan gdi-userportal search-index rebuild).
    """
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import (
        bulk_insert_translations,
        read_csv,
    )

    rows, problems = read_csv(csv_file)
    if problems:
        click.echo(click.style("The file has problems, nothing was written:", fg="red"))
        for problem in problems:
            click.echo(f"  - {problem}")
        raise click.exceptions.Exit(1)

    terms = len({term for term, _, _ in rows})
    languages = ", ".join(sorted({lang for _, _, lang in rows})) or "-"
    if dry_run:
        click.echo(f"Dry run: {len(rows)} label(s) for {terms} term(s) in {languages} would be written.")
        return
    count = bulk_insert_translations(rows)
    click.echo(click.style(f"Wrote {count} label(s) for {terms} term(s) in {languages}.", fg="green"))
    click.echo("Run `ckan gdi-userportal search-index rebuild` so that the datasets are found by the new labels.")


@translations.command("status")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def status(as_json):
    """Show term translation migration status."""
    from ckanext.gdi_userportal.migrations import get_migration_status
    
    try:
        migration_status = get_migration_status()
        
        if as_json:
            click.echo(json.dumps(migration_status, indent=2))
            return
        
        click.echo("\n=== Term Translation Migration Status ===\n")
        click.echo(f"Current version: {migration_status['current_version'] or 'None'}")
        click.echo(f"Total migrations: {migration_status['total_migrations']}")
        click.echo(f"Applied: {migration_status['applied_count']}")
        click.echo(f"Pending: {migration_status['pending_count']}")
        
        click.echo("\n--- Migrations ---")
        for m in migration_status["migrations"]:
            status_icon = click.style("✓", fg="green") if m["applied"] else click.style("○", fg="yellow")
            click.echo(f"  {status_icon} {m['version']}")
            click.echo(f"      {m['description']}")
            
    except Exception as e:
        click.echo(click.style(f"\n✗ Failed to get status: {e}", fg="red"))
        raise click.Abort()


@translations.command("downgrade")
@click.argument("version")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation")
def downgrade(version, yes):
    """Downgrade (remove) a specific migration."""
    from ckanext.gdi_userportal.migrations import downgrade_migration, get_migration_by_version
    
    module = get_migration_by_version(version)
    if not module:
        click.echo(click.style(f"✗ Migration '{version}' not found", fg="red"))
        raise click.Abort()
    
    description = getattr(module, "description", "")
    
    if not yes:
        click.echo(f"\nAbout to downgrade migration: {version}")
        click.echo(f"Description: {description}")
        
        if not click.confirm("\nAre you sure you want to proceed?"):
            click.echo("Aborted.")
            return
    
    try:
        results = downgrade_migration(version)
        
        if results.get("success"):
            click.echo(click.style(f"\n✓ Migration {version} downgraded successfully", fg="green"))
            click.echo(f"Translations removed: {results['translations_removed']}")
        else:
            click.echo(click.style(f"\n✗ Downgrade failed: {results.get('error', 'Unknown error')}", fg="red"))
            
    except Exception as e:
        click.echo(click.style(f"\n✗ Downgrade failed: {e}", fg="red"))
        raise click.Abort()


@translations.command("create")
@click.argument("description")
def create(description):
    """Create a new migration version file.
    
    Example: ckan gdi-userportal translations create "add country translations"
    """
    from ckanext.gdi_userportal.migrations import get_migration_status
    
    try:
        # Get current status to determine next version number
        status = get_migration_status()
        migrations = status.get("migrations", [])
        
        if migrations:
            # Get the last version number and increment
            last_version = migrations[-1]["version"]
            try:
                last_num = int(last_version.split("_")[0])
                next_num = last_num + 1
            except (ValueError, IndexError):
                next_num = len(migrations) + 1
            down_revision = last_version
        else:
            next_num = 1
            down_revision = None
        
        # Create filename
        slug = description.lower().replace(" ", "_").replace("-", "_")
        slug = "".join(c for c in slug if c.isalnum() or c == "_")[:50]
        version = f"{next_num:03d}"
        filename = f"{version}_{slug}.py"
        
        # Get versions directory path
        versions_dir = os.path.join(
            os.path.dirname(__file__),
            "migrations", "versions"
        )
        filepath = os.path.join(versions_dir, filename)
        
        # Generate migration content
        down_rev_str = f'"{down_revision}"' if down_revision else "None"
        content = f'''# SPDX-FileCopyrightText: 2024 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""
{description}

Revision ID: {version}
Revises: {down_revision or 'None'}
Create Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

from typing import Union, List, Tuple

# revision identifiers
revision: str = "{version}"
down_revision: Union[str, None] = {down_rev_str}
description: str = "{description}"


# Define your translations here
# Format: (term, translation, lang_code)
TRANSLATIONS: List[Tuple[str, str, str]] = [
    # Example:
    # ("my_field", "My Field", "en"),
    # ("my_field", "Mijn Veld", "nl"),
]


def upgrade() -> int:
    """Apply the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import bulk_insert_translations
    return bulk_insert_translations(TRANSLATIONS)


def downgrade() -> int:
    """Revert the migration."""
    from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import delete_translations_by_terms
    return delete_translations_by_terms(TRANSLATIONS)
'''
        
        # Write the file
        with open(filepath, "w") as f:
            f.write(content)
        
        click.echo(click.style(f"\n✓ Created new migration:", fg="green"))
        click.echo(f"  Version: {version}")
        click.echo(f"  File: {filename}")
        click.echo(f"  Path: {filepath}")
        click.echo(f"\nEdit the TRANSLATIONS list in the file to add your translations.")
        
    except Exception as e:
        click.echo(click.style(f"\n✗ Failed to create migration: {e}", fg="red"))
        raise click.Abort()


@translations.command("show")
@click.argument("version")
def show(version):
    """Show details of a specific migration."""
    from ckanext.gdi_userportal.migrations import get_migration_by_version
    
    module = get_migration_by_version(version)
    
    if not module:
        click.echo(click.style(f"✗ Migration '{version}' not found", fg="red"))
        raise click.Abort()
    
    click.echo(f"\n=== Migration: {module.revision} ===\n")
    click.echo(f"Description: {getattr(module, 'description', 'N/A')}")
    click.echo(f"Down revision: {getattr(module, 'down_revision', None) or 'None (initial)'}")
    
    # Try to get translations if available
    if hasattr(module, "TRANSLATIONS"):
        translations = module.TRANSLATIONS
        click.echo(f"Translations: {len(translations)}")
        
        click.echo("\n--- Sample Translations ---")
        by_lang = {}
        for term, translation, lang in translations[:20]:  # Show first 20
            if lang not in by_lang:
                by_lang[lang] = []
            by_lang[lang].append((term, translation))
        
        for lang, items in sorted(by_lang.items()):
            click.echo(f"\n  [{lang.upper()}]")
            for term, translation in items[:5]:  # Show first 5 per language
                term_display = term[:50] + "..." if len(term) > 50 else term
                click.echo(f"    {term_display} → {translation}")
            if len(items) > 5:
                click.echo(f"    ... and {len(items) - 5} more")
    else:
        click.echo("\n(Migration loads translations dynamically)")


@gdi_userportal.group()
def profiles():
    """Metadata profile commands."""
    pass


@profiles.command("prune")
@click.option("--delete", "delete", is_flag=True, help="Remove the orphaned extras. Without it nothing is changed.")
@click.option("--yes", "-y", is_flag=True, help="With --delete: do not ask for confirmation")
def prune(delete, yes):
    """List the dataset extras that belong only to metadata profiles that are not enabled.

    A dry run unless --delete is given. The enabled profiles are read from the CKAN config the
    profile generator wrote at container start, so run it in the same deployment. Extras shared
    with an enabled profile are never listed, and neither are related_resource and source,
    which every profile keeps. Harvest sources that name a retired profile are listed, not changed, and the
    datasets they harvested are hidden, not retired: their extras are reported and never deleted. A delete
    sets metadata_modified of the datasets it changed.
    """
    import ckan.model as model
    from ckan.lib import search
    from ckan.plugins import toolkit
    from ckanext.gdi_userportal.profile_packs import generator
    from ckanext.gdi_userportal.profile_packs import prune as profile_prune

    raw_profiles = toolkit.config.get(generator.OPTION_PROFILES)
    if not (raw_profiles or "").strip():
        raise click.ClickException(
            f"{generator.OPTION_PROFILES} is not set, so the enabled profiles are unknown. "
            "Start CKAN once so the profile generator writes it. Nothing was changed."
        )
    try:
        enabled = generator.parse_profiles(raw_profiles)
        retired = generator.retired_fields(enabled)
    except generator.ProfileError as error:
        raise click.ClickException(f"{error}. Nothing was changed.")

    session = model.Session
    found = profile_prune.find_orphaned_extras(session, set(retired["dataset_fields"]))
    sources = profile_prune.find_sources_with_retired_profile(session, enabled)
    # a dataset that follows a retired profile (the one recorded on it, else its source's) is hidden, not
    # retired: it keeps its extras
    orphans, hidden = profile_prune.split_hidden(
        found, profile_prune.hidden_package_ids(session, [orphan.package_id for orphan in found], sources, enabled)
    )
    for line in profile_prune.format_report(enabled, retired, orphans, sources, deleting=delete, hidden=hidden):
        click.echo(line)

    if not delete or not orphans:
        return
    if not yes:
        click.confirm(f"Delete these extras from {len(orphans)} dataset(s)? This cannot be undone.", abort=True)

    try:
        deleted = profile_prune.delete_orphaned_extras(session, orphans)
        session.commit()
    except Exception:
        session.rollback()
        raise
    click.echo(click.style(f"Deleted {deleted} extra(s) from {len(orphans)} dataset(s).", fg="green"))

    failed = []
    for orphan in orphans:
        try:
            search.rebuild(package_id=orphan.package_id)
        except Exception as error:  # the data is already pruned; say which documents are stale
            failed.append(orphan.name)
            log.exception("prune could not reindex dataset %s (%s)", orphan.name, orphan.package_id)
            click.echo(click.style(f"  could not reindex {orphan.name}: {error}", fg="yellow"))
    if failed:
        click.echo(click.style("Run `ckan gdi-userportal search-index rebuild` to refresh the index.", fg="yellow"))
        # The extras are gone, so the run is not a success, but the exit code must say the index is stale.
        raise click.ClickException(
            f"{len(failed)} of {len(orphans)} dataset(s) could not be reindexed: {', '.join(failed)}"
        )
    click.echo(f"Reindexed {len(orphans)} dataset(s).")


@profiles.command("conformance")
@click.option("--profile", default=None, help="Only this enabled profile. Default: every enabled profile.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def conformance(profile, as_json):
    """List the datasets that do not conform to the enabled metadata profiles.

    Read-only. A dataset conforms to a profile when every property the profile makes mandatory at its
    access layer has a value. Computed from the search on every run: the datasets of a harvest source
    whose profile is not enabled are hidden from it and so not listed.
    """
    from ckan.plugins import toolkit
    from ckanext.gdi_userportal import conformance_service
    from ckanext.gdi_userportal.logic.action.get import conformance_report_for

    try:
        site_user = toolkit.get_action("get_site_user")({"ignore_auth": True}, {})
        context = {"user": site_user["name"]}
        toolkit.check_access("gdi_metadata_profile_conformance_report", context, {})
        # the whole catalogue, not the capped list the action returns
        report = conformance_report_for(context, profile, max_items=None)
    except toolkit.ValidationError as error:
        raise click.ClickException("; ".join(f"{key}: {message}" for key, message in error.error_summary.items()))

    if as_json:
        click.echo(json.dumps(report, indent=2))
        return
    for line in conformance_service.format_report(report):
        click.echo(line)


@gdi_userportal.command("clean-blank-values")
@click.option("--apply", "apply", is_flag=True, help="Save the datasets again without the empty values. Without it nothing is changed.")
@click.option("--yes", "-y", is_flag=True, help="With --apply: do not ask for confirmation")
def clean_blank_values(apply, yes):
    """List the empty values stored with active datasets and resources, and with --apply remove them.

    Empty values are left out when a dataset is saved (blank_values.py). This cleans up the ones already stored:
    an extra that is empty (``""``, ``[]``, ``{"en": "", "nl": ""}``) is removed, one with empty parts is rewritten
    without them. Only the fields of the dataset schema are looked at. A dry run unless --apply is given.

    --apply saves each affected dataset again through the ``package_patch`` action, as an edit would: it is
    validated, recorded in the activity stream, gets a new modification time and is reindexed. A dataset whose stored
    data no longer validates is reported and left as it is.
    """
    import ckan.model as model
    from ckanext.gdi_userportal import blank_values_cleanup, schema_access
    from ckanext.gdi_userportal.logic.action import blank_values as blank_values_action

    def field_names(dataset_type):
        schema = schema_access.dataset_schema(dataset_type)
        dataset = {f.get("field_name") for f in schema.get("dataset_fields") or []} - blank_values_action.core_dataset_fields()
        resource = {f.get("field_name") for f in schema.get("resource_fields") or []} - blank_values_action.core_resource_fields()
        return dataset, resource

    session = model.Session
    try:
        changes = blank_values_cleanup.find_changes(session, field_names)
    except schema_access.DatasetSchemaUnavailable as error:
        raise click.ClickException(f"{error}; nothing was changed") from error
    unreadable = blank_values_cleanup.find_unreadable(session)
    for line in blank_values_cleanup.format_report(changes, deleting=apply, unreadable=unreadable):
        click.echo(line)

    failures = []
    if apply and changes:
        failures = _apply_blank_values_cleanup(changes, yes)
    problems = []
    if failures:
        problems.append(f"{len(failures)} dataset(s) could not be saved, see above; they are unchanged.")
    if unreadable:
        # the parseable values are cleaned above; the exit code says that the rest still needs a look
        problems.append(f"{len(unreadable)} resource(s) have extras that could not be parsed, see above. Fix them by hand.")
    if problems:
        raise click.ClickException(" ".join(problems))


def _apply_blank_values_cleanup(changes, yes):
    """Save the affected datasets again through ``package_patch``; return the ones that could not be saved."""
    import ckan.model as model
    from ckan.plugins import toolkit
    from ckanext.gdi_userportal import blank_values_cleanup

    if not yes:
        click.confirm(
            "Save these datasets again without the empty values? Each save is a new version "
            "(activity stream, modification time).",
            abort=True,
        )

    site_user = toolkit.get_action("get_site_user")({"ignore_auth": True}, {})
    patch = toolkit.get_action("package_patch")

    def patch_dataset(package_id):
        try:
            # package_patch hands the dataset to package_update, which leaves the empty values out and reindexes
            patch({"user": site_user["name"]}, {"id": package_id})
        except Exception:
            model.Session.rollback()
            raise

    result = blank_values_cleanup.apply_changes(patch_dataset, changes)
    click.echo(click.style(f"Saved {len(result.saved)} dataset(s) without their empty values.", fg="green"))
    for failure in result.failures:
        click.echo(click.style(f"  could not save {failure.package_name} ({failure.package_id}): {failure.error}", fg="yellow"))
    return result.failures


@gdi_userportal.group("search-index")
def search_index():
    """Rebuild and clear the search index, with search_index.* events."""
    pass


@search_index.command("rebuild")
@click.argument("package_id", required=False)
@click.option("--only-missing", is_flag=True, help="Index the datasets that are not indexed yet")
@click.option("--clear", is_flag=True, help="Clear the index first (a full rebuild only)")
def search_index_rebuild(package_id, only_missing, clear):
    """Rebuild the index of one dataset, or of all of them. Exits 1 when a dataset could not be indexed."""
    from ckanext.gdi_userportal.observability.search_index import rebuild

    result = rebuild(package_id=package_id, only_missing=only_missing, clear=clear)
    click.echo("indexed {indexed}, failed {failed}".format(**result))
    if result["failed"]:
        raise SystemExit(1)


@search_index.command("clear")
@click.argument("package_id", required=False)
def search_index_clear(package_id):
    """Clear the index of one dataset, or of all of them."""
    from ckanext.gdi_userportal.observability.search_index import clear

    clear(package_id)


def get_commands():
    """Return CLI commands for this extension."""
    return [gdi_userportal]
