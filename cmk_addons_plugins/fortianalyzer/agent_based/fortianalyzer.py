"""
Compatibility imports for precompiled FortiAnalyzer checks created before the module split.

Implementations and plugin registrations live in the feature modules. Historical
attributes are resolved on demand so existing compiled imports keep working,
without exposing duplicate registrations during plugin discovery.
"""

from importlib import import_module


_EXPORTS = {
    'port_state': '.fortianalyzer_interfaces',
    'discover_interfaces': '.fortianalyzer_interfaces',
    'check_interfaces': '.fortianalyzer_interfaces',
    'check_plugin_fortianalyzer_interfaces': '.fortianalyzer_interfaces',
    'check_adom_archive': '.fortianalyzer_adoms',
    'check_plugin_fortianalyzer_adom_archive': '.fortianalyzer_adoms',
    'last_logs': '.fortianalyzer_adoms',
    'discover_last_log': '.fortianalyzer_adoms',
    'check_plugin_fortianalyzer_last_log': '.fortianalyzer_adoms',
    'check_last_log': '.fortianalyzer_adoms',
    'RESOURCE_MEMORY': '.fortianalyzer_resources',
    'RESOURCE_PERCENTAGES': '.fortianalyzer_resources',
    'SYSTEM_FIELDS': '.fortianalyzer_system',
    'agent_section_fortianalyzer': '.fortianalyzer_api',
    'check_adom_logvolume': '.fortianalyzer_logvolume',
    'check_adom_rates': '.fortianalyzer_adoms',
    'check_adoms': '.fortianalyzer_adoms',
    'check_archive': '.fortianalyzer_adoms',
    'check_api': '.fortianalyzer_api',
    'host_labels_fortianalyzer': '.fortianalyzer_api',
    'check_combined_resources': '.fortianalyzer_resources',
    'check_license': '.fortianalyzer_license',
    'check_lograte': '.fortianalyzer_adoms',
    'check_logvolume': '.fortianalyzer_logvolume',
    'check_managed': '.fortianalyzer_managed',
    'check_plugin_fortianalyzer_adom_logvolume': '.fortianalyzer_logvolume',
    'check_plugin_fortianalyzer_adoms': '.fortianalyzer_adoms',
    'check_plugin_fortianalyzer_api': '.fortianalyzer_api',
    'check_plugin_fortianalyzer_license': '.fortianalyzer_license',
    'check_plugin_fortianalyzer_managed': '.fortianalyzer_managed',
    'check_plugin_fortianalyzer_resources': '.fortianalyzer_resources',
    'check_plugin_fortianalyzer_resources_combined': '.fortianalyzer_resources',
    'check_plugin_fortianalyzer_support': '.fortianalyzer_support',
    'check_plugin_fortianalyzer_system': '.fortianalyzer_system',
    'check_plugin_fortianalyzer_total': '.fortianalyzer_adoms',
    'check_plugin_fortianalyzer_total_logvolume': '.fortianalyzer_logvolume',
    'check_resources': '.fortianalyzer_resources',
    'check_support': '.fortianalyzer_support',
    'check_system_info': '.fortianalyzer_system',
    'check_plugin_fortianalyzer_system_info': '.fortianalyzer_system',
    'check_system': '.fortianalyzer_system',
    'check_total': '.fortianalyzer_adoms',
    'check_total_logvolume': '.fortianalyzer_logvolume',
    'check_total_rates': '.fortianalyzer_adoms',
    'count': '..lib.common',
    'discover_adom_archive': '.fortianalyzer_adoms',
    'discover_adoms': '.fortianalyzer_adoms',
    'discover_logvolume': '.fortianalyzer_logvolume',
    'discover_resources': '.fortianalyzer_resources',
    'discover_retired_resources': '.fortianalyzer_resources',
    'discover_single': '..lib.common',
    'discover_gui_single': '..lib.common',
    'discover_system': '.fortianalyzer_system',
    'discover_total_logvolume': '.fortianalyzer_logvolume',
    'expiry_date': '.fortianalyzer_support',
    'log_values': '.fortianalyzer_adoms',
    'number': '..lib.common',
    'parse_fortianalyzer': '.fortianalyzer_api',
    'source': '..lib.common',
    'volume_rows': '.fortianalyzer_logvolume',
}


def __getattr__(name):
    """
    Resolve a historical function, constant or plugin registration by name.

    Input:
        name: Attribute imported by a previously compiled Checkmk check.

    Output:
        The original object from its feature module; raises AttributeError for
        names outside the compatibility exports.

    """
    try:
        module = _EXPORTS[name]
    except KeyError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    return getattr(import_module(module, __package__), name)
