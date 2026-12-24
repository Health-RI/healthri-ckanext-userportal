# SPDX-FileCopyrightText: 2024 PNED G.I.E.
# SPDX-FileContributor: Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

import json
import os
from datetime import datetime
from dateutil.parser import isoparse
import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit
from ckan import model
from ckanext.gdi_userportal.helpers import get_helpers as get_portal_helpers
from ckanext.gdi_userportal.languages import fall_back_to_available_languages
from ckanext.gdi_userportal import agent_names, indexing, place_labels, schema_access
from ckanext.gdi_userportal.profile_packs import schema_fields
from ckanext.gdi_userportal.logic.action.translation_utils import get_all_translations
from ckanext.gdi_userportal.validation import enforce_utc_time
from ckanext.gdi_userportal.temporal_coverage import (
    TEMPORAL_COVERAGE_RANGE_FIELD as TEMPORAL_COVERAGE_SOLR_FIELD,
    TEMPORAL_COVERAGE_MIN_FIELD,
    TEMPORAL_COVERAGE_MAX_FIELD,
    TEMPORAL_MIN_PARAM,
    TEMPORAL_MAX_PARAM,
)
from ckanext.gdi_userportal.logic.action import blank_values as blank_values_action
from ckanext.gdi_userportal.logic.action.get import (
    gdi_dataset_help_texts_show,
    enhanced_package_search,
    enhanced_package_show,
    gdi_filter_help_texts_show,
    gdi_metadata_profile_conformance,
    gdi_metadata_profile_conformance_report,
    gdi_terms_to_translate,
    package_autocomplete,
    package_list,
)
from ckanext.gdi_userportal.logic.auth.get import (
    config_option_show,
    gdi_dataset_help_texts_show as gdi_dataset_help_texts_show_auth,
    gdi_filter_help_texts_show as gdi_filter_help_texts_show_auth,
    gdi_metadata_profile_conformance as gdi_metadata_profile_conformance_auth,
    gdi_metadata_profile_conformance_report as gdi_metadata_profile_conformance_report_auth,
    gdi_terms_to_translate as gdi_terms_to_translate_auth,
    package_show as package_show_auth,
)
from ckanext.gdi_userportal import profile_visibility
from ckanext.gdi_userportal.csrf_origin import install_csrf_origin_check
from ckanext.gdi_userportal.validation import gdi_hex_binary, scheming_isodatetime_flex
from ckanext.gdi_userportal.observability import harvest_events
from ckanext.gdi_userportal.observability.otel import ClientAddressScrubber
from ckanext.gdi_userportal.observability.request_log import install_request_logging
from ckanext.gdi_userportal.observability.setup import configure_logging

from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.instrumentation.flask import FlaskInstrumentor

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

import logging

log = logging.getLogger(__name__)

OTEL_EXPORTER_OTLP_PROTOCOL = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "http/protobuf").lower()
_ALLOWED_OTEL_EXPORTER_OTLP_PROTOCOLS = {"grpc", "http/protobuf"}

if OTEL_EXPORTER_OTLP_PROTOCOL not in _ALLOWED_OTEL_EXPORTER_OTLP_PROTOCOLS:
    log.warning(
        "Invalid OTEL_EXPORTER_OTLP_PROTOCOL=%r; falling back to 'http/protobuf'. "
        "Allowed values are: %s",
        OTEL_EXPORTER_OTLP_PROTOCOL,
        ", ".join(sorted(_ALLOWED_OTEL_EXPORTER_OTLP_PROTOCOLS)),
    )
    OTEL_EXPORTER_OTLP_PROTOCOL = "http/protobuf"

if OTEL_EXPORTER_OTLP_PROTOCOL == "grpc":
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
else:
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

SOLR_DATETIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def setup_opentelemetry():
    # Resource.create reads OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES (deployment.environment, service.version),
    # so the deployment names the service; "catalog-ckan" is the default.
    resource = Resource.create({SERVICE_NAME: os.getenv("OTEL_SERVICE_NAME") or "catalog-ckan"})

    traceProvider = TracerProvider(resource=resource)
    # Before the exporter: no client address leaves the process (observability/otel.py)
    traceProvider.add_span_processor(ClientAddressScrubber())
    processor = BatchSpanProcessor(OTLPSpanExporter())
    traceProvider.add_span_processor(processor)
    trace.set_tracer_provider(traceProvider)

    reader = PeriodicExportingMetricReader(OTLPMetricExporter())
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)


class GdiUserPortalPlugin(plugins.SingletonPlugin):
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IFacets, inherit=True)
    plugins.implements(plugins.IAuthFunctions)
    plugins.implements(plugins.IActions)
    plugins.implements(plugins.IBlueprint)
    plugins.implements(plugins.IPackageController)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITemplateHelpers, inherit=True)
    plugins.implements(plugins.IMiddleware, inherit=True)
    plugins.implements(plugins.IConfigurable, inherit=True)
    plugins.implements(plugins.IClick)

    # IConfigurer

    def update_config(self, config_):
        # Only override the header to add Harvest Sources to the nav.
        toolkit.add_template_directory(config_, "templates")

        # IConfigurer

    def update_config_schema(self, schema):
        ignore_missing = toolkit.get_validator("ignore_missing")
        unicode_safe = toolkit.get_validator("unicode_safe")
        int_validator = toolkit.get_validator("int_validator")
        schema.update(
            {
                "ckanext.gdi_userportal.intro_text": [ignore_missing, unicode_safe],
                "ckan.harvest.timeout": [ignore_missing, int_validator]
            }
        )
        return schema

    # IFacets

    def _update_facets(self, facets_dict):
        facets_dict.pop("groups", None)
        facets_dict["vocab_in_series_title"] = toolkit._("Dataset series")
        return facets_dict

    def dataset_facets(self, facets_dict, package_type):
        return self._update_facets(facets_dict)

    def group_facets(self, facets_dict, group_type, package_type):
        return self._update_facets(facets_dict)

    def organization_facets(self, facets_dict, organization_type, package_type):
        return self._update_facets(facets_dict)

    # IAuthFunctions

    def get_auth_functions(self):
        return {
            "config_option_show": config_option_show,
            "gdi_dataset_help_texts_show": gdi_dataset_help_texts_show_auth,
            "gdi_filter_help_texts_show": gdi_filter_help_texts_show_auth,
            "gdi_metadata_profile_conformance": gdi_metadata_profile_conformance_auth,
            "gdi_metadata_profile_conformance_report": gdi_metadata_profile_conformance_report_auth,
            "gdi_terms_to_translate": gdi_terms_to_translate_auth,
            "package_show": package_show_auth,
        }

    def get_actions(self):
        return {
            "enhanced_package_search": enhanced_package_search,
            "enhanced_package_show": enhanced_package_show,
            "gdi_dataset_help_texts_show": gdi_dataset_help_texts_show,
            "gdi_filter_help_texts_show": gdi_filter_help_texts_show,
            "gdi_metadata_profile_conformance": gdi_metadata_profile_conformance,
            "gdi_metadata_profile_conformance_report": gdi_metadata_profile_conformance_report,
            "gdi_terms_to_translate": gdi_terms_to_translate,
            # a dataset is saved without the fields that hold nothing (logic/action/blank_values.py)
            "package_create": blank_values_action.package_create,
            "package_update": blank_values_action.package_update,
            "package_autocomplete": package_autocomplete,
            "package_list": package_list,
            # the harvest job events (ckanext-harvest is not changed: these chain its actions)
            "harvest_send_job_to_gather_queue": harvest_events.harvest_send_job_to_gather_queue,
            "harvest_jobs_run": harvest_events.harvest_jobs_run,
            "harvest_job_abort": harvest_events.harvest_job_abort,
        }

    def get_helpers(self):
        return get_portal_helpers()

    # IBlueprint
    def get_blueprint(self):
        """
        Ensure DCAT exports work for both datasets and dataset series without relying on
        HTTP redirects. Some clients (e.g. REST clients with redirect-following disabled)
        treat redirects as errors.
        """
        from ckanext.dcat.helpers import endpoints_enabled
        from ckanext.gdi_userportal.conformance_view import blueprint as conformance_blueprint

        if not endpoints_enabled():
            return [conformance_blueprint()]

        from flask import Blueprint
        import ckanext.dcat.utils as dcat_utils

        bp = Blueprint("gdi_userportal_dcat_export_alias", __name__)

        def export_dataset_in_format(_id, _format):
            return dcat_utils.read_dataset_page(_id, _format)

        def view_for_format(_format):
            def view(_id):
                return export_dataset_in_format(_id, _format)

            return view

        for fmt in ("jsonld", "rdf", "ttl", "xml", "n3"):
            bp.add_url_rule(
                f"/dataset/<_id>.{fmt}",
                view_func=view_for_format(fmt),
                endpoint=f"export_dataset_{fmt}",
            )
            bp.add_url_rule(
                f"/dataset_series/<_id>.{fmt}",
                view_func=view_for_format(fmt),
                endpoint=f"export_dataset_series_{fmt}",
            )

        return [bp, conformance_blueprint()]

    def read(self, entity):
        pass

    def create(self, entity):
        pass

    def edit(self, entity):
        pass

    def authz_add_role(self, object_role):
        pass

    def authz_remove_role(self, object_role):
        pass

    def delete(self, entity):
        pass

    @staticmethod
    def _caller_is_sysadmin():
        """Whether the request that runs this search is by a sysadmin; code outside a request is not."""
        return bool(getattr(toolkit.current_user, "sysadmin", False))

    def before_dataset_search(self, search_params):
        # the datasets of a metadata profile that is not enabled are not found, except by a sysadmin
        if not self._caller_is_sysadmin():
            search_params = profile_visibility.hide_from_search(
                search_params, model.Session, profile_visibility.configured_profiles(toolkit.config)
            )

        extras = search_params.get("extras") or {}
        raw_min = extras.get(TEMPORAL_MIN_PARAM)
        raw_max = extras.get(TEMPORAL_MAX_PARAM)

        if not raw_min and not raw_max:
            return search_params

        min_value = self._to_solr_datetime(raw_min) if raw_min else None
        max_value = self._to_solr_datetime(raw_max) if raw_max else None

        if raw_min and min_value is None:
            raise toolkit.ValidationError(
                {TEMPORAL_MIN_PARAM: [toolkit._("Invalid date/time value")]}
            )
        if raw_max and max_value is None:
            raise toolkit.ValidationError(
                {TEMPORAL_MAX_PARAM: [toolkit._("Invalid date/time value")]}
            )
        if min_value and max_value and min_value > max_value:
            raise toolkit.ValidationError(
                {
                    TEMPORAL_MIN_PARAM: [
                        toolkit._(f"Must not be later than {TEMPORAL_MAX_PARAM}")
                    ]
                }
            )

        fq_list = list(search_params.get("fq_list") or [])
        fq_list.append(
            f"{TEMPORAL_COVERAGE_SOLR_FIELD}:[{min_value or '*'} TO {max_value or '*'}]"
        )
        search_params["fq_list"] = fq_list
        return search_params

    def after_dataset_search(self, search_results, search_params):
        return search_results

    def _to_solr_datetime(self, value):
        """Normalize a datetime (or ISO 8601 string) to a Solr-compatible UTC timestamp."""
        if isinstance(value, datetime):
            date = value
        elif value:
            try:
                date = isoparse(value)
            except (TypeError, ValueError):
                return None
        else:
            return None

        return enforce_utc_time(date).strftime(SOLR_DATETIME_FORMAT)

    def _build_temporal_coverage_ranges(self, data_dict):
        """Turn the temporal_coverage repeating field into Solr DateRangeField values.

        Each period becomes one entry of "[start TO end]" (using "*" for an
        open/missing bound) in a multiValued field, so a single Solr range query can
        match if it intersects *any* of a dataset's periods (the default operator for
        this field type is "Intersects"), and datasets without temporal_coverage simply
        have no value to match against.

        A missing start or end bound is intentionally treated as open-ended/ongoing
        (matches any date before/after the bound that is present), not as "unknown" -
        e.g. a period with a start but no end represents coverage that continues
        indefinitely and will intersect any filter range from that start date onward.

        Also populates temporal_coverage_min/_max: the earliest start and latest end
        across only the *bounded* periods (open bounds are skipped, since "*" has no
        finite value). Solr's Stats Component does not support DateRangeField, so
        these single-valued fields let enhanced_package_search compute a displayable
        min/max range via sorted queries instead.
        """
        raw_periods = data_dict.pop("temporal_coverage", None)
        if raw_periods is None:
            return data_dict

        if isinstance(raw_periods, str):
            try:
                raw_periods = json.loads(raw_periods)
            except json.JSONDecodeError:
                log.warning(
                    "Could not parse temporal_coverage as JSON, dropping value: %r",
                    raw_periods,
                )
                return data_dict

        if not isinstance(raw_periods, list):
            return data_dict

        ranges, bounded_starts, bounded_ends = self._parse_temporal_periods(raw_periods)

        if ranges:
            data_dict[TEMPORAL_COVERAGE_SOLR_FIELD] = ranges
        if bounded_starts:
            data_dict[TEMPORAL_COVERAGE_MIN_FIELD] = min(bounded_starts)
        if bounded_ends:
            data_dict[TEMPORAL_COVERAGE_MAX_FIELD] = max(bounded_ends)
        return data_dict

    def _parse_temporal_periods(self, raw_periods):
        """Build Solr range strings plus the bounded start/end values they contain."""
        ranges = []
        bounded_starts = []
        bounded_ends = []
        for period in raw_periods:
            if not isinstance(period, dict):
                continue
            start = self._to_solr_datetime(period.get("start"))
            end = self._to_solr_datetime(period.get("end"))
            if not start and not end:
                continue
            ranges.append(f"[{start or '*'} TO {end or '*'}]")
            if start:
                bounded_starts.append(start)
            if end:
                bounded_ends.append(end)
        return ranges, bounded_starts, bounded_ends

    def _parse_series_ids(self, in_series):
        if not in_series:
            return []

        if isinstance(in_series, list):
            return in_series

        if isinstance(in_series, str):
            try:
                parsed = json.loads(in_series)
            except json.JSONDecodeError:
                return [in_series]

            if isinstance(parsed, list):
                return parsed

            if parsed:
                return [parsed]

        return []

    def _labels_of(self, terms):
        """The labels of the terms. A failed lookup is tried once more; the second failure is raised."""
        try:
            return get_all_translations(terms)
        except Exception:  # noqa: BLE001 - tried once more before the dataset is indexed without the labels
            log.warning("Retrying the term translations for Solr indexing", exc_info=True)
            return get_all_translations(terms)

    def _dataset_fields(self, data_dict):
        """The fields of the schema of this dataset type. A schema that cannot be read raises: a document indexed
        without it would be stored with raw values that search does not find."""
        return schema_access.dataset_fields(data_dict.get("type"))

    def before_dataset_index(self, data_dict):
        data_dict = self._build_temporal_coverage_ranges(data_dict)

        series_ids = self._parse_series_ids(data_dict.get("in_series"))
        series_names = []
        series_titles = []
        if series_ids:
            data_dict["vocab_in_series"] = series_ids

            for series_id in series_ids:
                try:
                    series_dict = toolkit.get_action("package_show")(
                        {"ignore_auth": True}, {"id": series_id}
                    )
                except (toolkit.ObjectNotFound, toolkit.NotAuthorized):
                    continue

                if series_dict.get("name"):
                    series_names.append(series_dict["name"])
                if series_dict.get("title"):
                    series_titles.append(series_dict["title"])

            if series_names:
                data_dict["vocab_in_series_name"] = list(
                    dict.fromkeys(series_names)
                )
            if series_titles:
                data_dict["vocab_in_series_title"] = list(
                    dict.fromkeys(series_titles)
                )

        # what is indexed under which Solr field follows the "solr" key of the fields in the schema (indexing.py)
        fields = self._dataset_fields(data_dict)
        labels_missing = []

        def labels(terms):
            try:
                return self._labels_of(terms)
            except Exception:  # noqa: BLE001 - the dataset is indexed without labels, and marked so
                labels_missing.append(True)
                log.exception(
                    "Dataset %s is indexed without the labels of its terms: the term translations could not be read",
                    data_dict.get("id") or data_dict.get("name"),
                )
                return {}
        data_dict = indexing.normalise_all(data_dict, fields)

        data_dict = indexing.canonicalise_uris_all(data_dict, fields)

        if data_dict.get("res_format"):
            data_dict["res_format"] = list(dict.fromkeys(data_dict.get("res_format")))

        data_dict = indexing.flatten_all(data_dict, fields)

        data_dict = indexing.merge_translated_keywords_all(data_dict, fields)
        # the free text: what the fields say and the labels of their terms (the "text" key of the fields)
        data_dict = indexing.free_text_all(
            data_dict,
            fields,
            translate=labels,
            resource_fields=schema_access.resource_fields(data_dict.get("type")),
        )
        data_dict = indexing.keep_one_value_all(data_dict, fields)
        # search_in_series holds the titles of the series, never the ids that free_text_all put there; a dataset in no
        # series, or in series that cannot be read, has none. Only a profile that marks in_series as searched has the field.
        if any(
            field.get("field_name") == "in_series" and schema_fields.search_subfields(field) is not None
            for field in fields
        ):
            if series_titles:
                data_dict["search_in_series"] = list(dict.fromkeys(series_titles))
            else:
                data_dict.pop("search_in_series", None)
        if labels_missing:
            # not a vocab_* name: schema.xml copies vocab_* into the free text, which would make these datasets findable by "true"
            data_dict["labels_missing"] = ["true"]

        return data_dict

    def before_dataset_view(self, pkg_dict):
        return pkg_dict

    def after_dataset_create(self, context, data_dict):
        self._register_labels(data_dict)
        return data_dict

    def after_dataset_update(self, context, data_dict):
        self._register_labels(data_dict)
        return data_dict

    def _register_labels(self, data_dict):
        """Store the labels a saved or harvested dataset brings or lacks, in CKAN's term_translation: the name of its
        agents in each language (agent_names.py) and the labels of the places of its geographical coverage that have none
        (place_labels.py). Never raises: a label must not fail the save or the harvest of a dataset."""
        ignore_auth = {"ignore_auth": True}

        def store(rows):
            toolkit.get_action("term_translation_update_many")(ignore_auth, {"data": rows})

        try:
            rows = agent_names.labels_of_names(data_dict, self._dataset_fields(data_dict))
            if rows:
                store(rows)
        except Exception:  # noqa: BLE001
            log.warning("The names of the agents of dataset %s were not stored", data_dict.get("id"), exc_info=True)

        try:
            if not data_dict.get("spatial_coverage"):
                return

            def known_languages(places):
                rows = toolkit.get_action("term_translation_show")(ignore_auth, {"terms": places})
                known = {}
                for row in rows:
                    known.setdefault(row["term"], set()).add(row["lang_code"])
                return known

            place_labels.register(data_dict, known_languages, store)
        except Exception:  # noqa: BLE001
            log.warning("The labels of the places of dataset %s were not stored", data_dict.get("id"), exc_info=True)

    def after_dataset_delete(self, context, data_dict):
        return data_dict

    def after_dataset_show(self, context, data_dict):
        if context.get("for_update"):
            # package_patch reads the dataset with for_update and saves what it gets back: the fallback is for
            # display only, so it must not reach the stored value
            return data_dict
        schema = toolkit.h.scheming_get_dataset_schema(data_dict.get("type", "dataset"))
        return fall_back_to_available_languages(data_dict, schema)

    def update_facet_titles(self, facet_titles):
        return facet_titles

    def get_validators(self):
        return {
            "scheming_isodatetime_flex": scheming_isodatetime_flex,
            "gdi_hex_binary": gdi_hex_binary,
        }

    # IConfigurable
    def configure(self, config):
        setup_opentelemetry()
        configure_logging()
        if not profile_visibility.option_is_set(config.get(profile_visibility.ENABLED_PROFILES_OPTION)):
            log.warning(
                "%s is not set: only the default profile is treated as enabled, so the datasets of harvest "
                "sources naming any other profile are hidden. Set it when the profile generator has not written it.",
                profile_visibility.ENABLED_PROFILES_OPTION,
            )

    # IMiddleware
    def make_middleware(self, app, config):
        FlaskInstrumentor().instrument_app(app)
        install_request_logging(app)
        install_csrf_origin_check(app, config.get("ckan.site_url"))
        return app

    # IClick
    def get_commands(self):
        from ckanext.gdi_userportal.cli import get_commands
        return get_commands()
