"""
FortiAnalyzer: System overview and version checks.
"""

from cmk.agent_based.v2 import CheckPlugin, Result, Service, State

from ..lib.common import discover_single, source


SYSTEM_FIELDS = ('Version',)


def discover_system(section):
    """
    Discover services for system.

    Input:
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Service objects according to the discovery conditions.

    """
    for field in SYSTEM_FIELDS:
        yield Service(item=field)


def check_system(item, section):
    """
    Report the FortiAnalyzer system version.

    Input:
        item: Service item identifying the monitored entity.
        section: Parsed agent data for the registered section.

    Output:
        Yields the version or an UNKNOWN result for unavailable data or an obsolete item.

    """
    if item not in SYSTEM_FIELDS:
        yield Result(state=State.UNKNOWN, summary='System service replaced by dedicated sensors; run service discovery')
        return
    data, error = source(section, 'system')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    value = data.get(item)
    if value is None or value == '':
        yield Result(state=State.UNKNOWN, summary='Missing field: ' + item)
        return
    yield Result(state=State.OK, summary=str(value))


check_plugin_fortianalyzer_system = CheckPlugin(
    name='fortianalyzer_system', sections=['fortianalyzer'], service_name='FortiAnalyzer System %s',
    discovery_function=discover_system, check_function=check_system)


def check_system_info(section):
    """
    Label the hostname and platform model and show local and HA peer serials in the summary and details.

    Input:
        section: Parsed FortiAnalyzer agent data containing the system status.

    Output:
        Yields a system result with available serials. Missing system status produces UNKNOWN.

    """
    data, error = source(section, 'system')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    values = []
    for field in ('Hostname', 'Platform Type', 'Serial Number', 'HA Mode'):
        value = data.get(field)
        values.append(value.strip() if isinstance(value, str) and value.strip() else 'unavailable')
    hostname, platform, serial, mode = values
    if all(value == 'unavailable' for value in values):
        yield Result(state=State.UNKNOWN, summary='System information unavailable')
        return
    details = f'Hostname: {hostname}\nPlatform Model: {platform}\nSerial Number: {serial}\nHA Mode: {mode}'
    summary = f'Hostname: {hostname}, Platform Model: {platform}, SN: {serial}, HA: {mode}'
    if 'ha_peer_serials' in data:
        peers = ', '.join(data['ha_peer_serials']) or 'unavailable'
        if data['ha_peer_serials']:
            summary += f', HA SN: {peers}'
        details += f'\nHA peer serial numbers: {peers}'
    yield Result(state=State.OK, summary=summary, details=details)


check_plugin_fortianalyzer_system_info = CheckPlugin(
    name='fortianalyzer_system_info', sections=['fortianalyzer'], service_name='FortiAnalyzer System Summary',
    discovery_function=discover_single, check_function=check_system_info)
