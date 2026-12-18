"""
FortiAnalyzer: ADOM discovery and monitoring checks.
"""

import math
import time
from collections import Counter
from datetime import date

from cmk.agent_based.v2 import CheckPlugin, Metric, Result, Service, State, check_levels, get_value_store

from ..lib.common import count, discover_single, number, source
from .fortianalyzer_logvolume import check_logvolume


def discover_adoms(section):
    """
    Discover services for ADOMs.

    Input:
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Service objects according to the discovery conditions.

    """
    data, error = source(section, 'adoms')
    if not error:
        for name in sorted(data):
            yield Service(item=name)


def log_values(entry):
    """
    Validate normalized ADOM log statistics.

    Input:
        entry: API record containing the relevant fields.

    Output:
        (logs_per_second, devices, vdoms), or None for invalid statistics.

    """
    if not isinstance(entry, dict) or entry.get('error'):
        return None
    rate = number(entry.get('logs_per_second'))
    devices, vdoms = count(entry.get('devices')), count(entry.get('vdoms'))
    if rate is None or rate < 0 or devices is None or vdoms is None:
        return None
    missing = count(entry.get('missing_vdoms', 0))
    if missing is None or missing > vdoms:
        return None
    return rate, devices, vdoms


def check_adom_rates(item, params, section):
    """
    Evaluate ADOM rates and report monitoring results.

    Input:
        item: Service item identifying the monitored entity.
        params: Checkmk rule parameters, including the configured thresholds.
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Result objects and metrics produced by the check or its helpers.

    """
    data, error = source(section, 'adoms')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    entry = data.get(item)
    if not isinstance(entry, dict):
        yield Result(state=State.UNKNOWN, summary='ADOM no longer returned by API; run service discovery')
        return
    if entry.get('error'):
        yield Result(state=State.UNKNOWN, summary=str(entry['error']))
        return
    values = log_values(entry)
    if values is None:
        yield Result(state=State.UNKNOWN, summary='Missing or invalid ADOM log statistics')
        return
    rate, devices, vdoms = values
    yield Result(state=State.OK, summary=f'Devices: {devices:.0f}, VDOMs: {vdoms:.0f}')
    yield Metric('devices', devices)
    yield Metric('vdoms', vdoms)
    missing = entry.get('missing_vdoms', 0)
    if missing:
        if missing == vdoms:
            yield Result(state=State.UNKNOWN, summary=f'No log rates reported for {missing} VDOMs')
        else:
            yield from check_lograte(params, rate, 'faz_reported_logs_per_second', missing, vdoms)
        return
    yield from check_lograte(params, rate)


def check_lograte(params, rate, metric='logs_per_second', missing=0, vdoms=0):
    """
    Evaluate log rate and report monitoring results.

    Input:
        params: Checkmk rule parameters, including the configured thresholds.
        rate: Reported log rate in logs per second.
        metric: Name of the emitted rate metric.
        missing: Number of VDOMs without a reported log rate.
        vdoms: Total number of VDOMs in the rate scope.

    Output:
        Yields Checkmk Result objects and metrics produced by the check or its helpers.

    """
    for result in check_levels(rate, levels_upper=params.get('upper'), levels_lower=params.get('lower'),
                               metric_name=metric, label='Log rate',
                               render_func=lambda value: f'{value:.2f} logs/s', boundaries=(0, None)):
        if missing and isinstance(result, Result):
            yield Result(state=result.state, summary=result.summary,
                         details=f'Rate coverage: {missing} of {vdoms:.0f} VDOMs without lograte. The displayed value is the sum of reported rates.')
        else:
            yield result


def check_total_rates(params, section):
    """
    Evaluate total rates and report monitoring results.

    Input:
        params: Checkmk rule parameters, including the configured thresholds.
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Result objects and metrics produced by the check or its helpers.

    """
    data, error = source(section, 'adoms')
    if error:
        yield Result(state=State.UNKNOWN, summary=error)
        return
    values = [log_values(entry) for entry in data.values()]
    failed = [name for name, entry in data.items() if log_values(entry) is None]
    partial = [name for name, entry in data.items() if log_values(entry) is not None and entry.get('missing_vdoms', 0)]
    excluded = section.get('adoms', {}).get('excluded', [])
    if excluded:
        yield Result(state=State.OK, summary='Explicitly excluded ADOMs: ' + ', '.join(excluded))
    if failed:
        yield Result(state=State.UNKNOWN, summary='Total log rate incomplete; failed ADOMs: ' + ', '.join(sorted(failed)))
        return
    try:
        total = math.fsum(entry[0] for entry in values)
    except OverflowError:
        yield Result(state=State.UNKNOWN, summary='Total log rate overflow')
        return
    if not math.isfinite(total):
        yield Result(state=State.UNKNOWN, summary='Invalid total log rate')
        return
    yield Result(state=State.OK, summary=f'ADOMs: {len(data)}')
    if partial:
        reported = sum(entry['vdoms'] - entry.get('missing_vdoms', 0) for entry in data.values())
        if reported == 0:
            yield Result(state=State.UNKNOWN, summary='No VDOM log rates reported')
        else:
            vdoms = sum(entry['vdoms'] for entry in data.values())
            yield from check_lograte(params, total, 'faz_reported_logs_per_second', vdoms - reported, vdoms)
        return
    yield from check_lograte(params, total)


def check_archive(archive):
    """
    Compare archive age with the target after an initial observation period.

    Input:
        archive: Minimum age and oldest file date for one ADOM.

    Output:
        Archive age and state or UNKNOWN when the file list is unavailable.

    """
    if archive.get('error'):
        yield Result(state=State.UNKNOWN, summary='Archive metadata unavailable', details=archive['error'])
        return
    if archive['days'] == 0:
        yield Result(state=State.OK, summary='ADOM archive retention set to 0 hours')
        return
    today = date.today().toordinal()
    store = get_value_store()
    first = store.get('archive_first_day', today)
    oldest = archive.get('oldest')
    if oldest:
        try:
            start = date.fromisoformat(oldest).toordinal()
            if start > today:
                raise ValueError
        except (TypeError, ValueError):
            yield Result(state=State.UNKNOWN, summary='Invalid archive start date')
            return
        first = min(first, start)
        age = today - start
        yield Metric('faz_archive_days', age)
        message = f'Oldest archive: {oldest} ({age} days)'
    else:
        age = 0
        message = 'No archived logs'
    store['archive_first_day'] = first
    target = archive['days']
    if today - first < target:
        yield Result(state=State.OK, summary=f'{message}, building up to {target} days')
    else:
        yield Result(state=State.WARN if age < target else State.OK, summary=f'{message}, target: {target} days')


def discover_adom_archive(params, section):
    """Select archive services from ADOMs already in the agent's monitoring scope."""
    mode = params.get('mode')
    names = {name for name in params.get('adoms', []) if name.strip()}
    if mode == 'all':
        yield from discover_adoms(section)
    elif mode == 'include':
        yield from (service for service in discover_adoms(section) if service.item in names)
    elif mode == 'exclude' and names:
        yield from (service for service in discover_adoms(section) if service.item not in names)


def check_adom_archive(item, section):
    """
    Check archive retention for one ADOM independently of log rate and SSH volume.

    Input:
        item: Name of the monitored ADOM.
        section: Parsed FortiAnalyzer data containing archive metadata by ADOM.

    Output:
        Yields the retention status and, when available, the archive age in days.
        Missing archive data for the ADOM yields UNKNOWN.

    """
    archive = section.get('archives', {}).get(item)
    if archive is None:
        yield Result(state=State.UNKNOWN, summary='Archive data unavailable for this ADOM')
        return
    yield from check_archive(archive)


check_plugin_fortianalyzer_adom_archive = CheckPlugin(
    name='fortianalyzer_adom_archive', sections=['fortianalyzer'],
    service_name='FortiAnalyzer ADOM %s Archive Retention',
    discovery_function=discover_adom_archive, check_function=check_adom_archive,
    discovery_ruleset_name='fortianalyzer_adom_archive_discovery', discovery_default_parameters={})


def check_adoms(item, params, section):
    """
    Evaluate ADOMs and report monitoring results.

    Input:
        item: Service item identifying the monitored entity.
        params: Checkmk rule parameters, including the configured thresholds.
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Result objects and metrics produced by the check or its helpers.

    """
    yield from check_adom_rates(item, params, section)
    if 'logvolume' in section:
        yield from check_logvolume({'levels': params.get('volume_levels')}, section, item, show_scope=False)


def check_total(params, section):
    """
    Evaluate total and report monitoring results.

    Input:
        params: Checkmk rule parameters, including the configured thresholds.
        section: Parsed agent data for the registered section.

    Output:
        Yields Checkmk Result objects and metrics produced by the check or its helpers.

    """
    yield from check_total_rates(params, section)
    if 'logvolume' in section:
        yield from check_logvolume({'levels': params.get('volume_levels')}, section, show_scope=False)


check_plugin_fortianalyzer_adoms = CheckPlugin(
    name='fortianalyzer_adoms', sections=['fortianalyzer'], service_name='FortiAnalyzer ADOM %s Log Metrics',
    discovery_function=discover_adoms, check_function=check_adoms,
    check_ruleset_name='fortianalyzer_adom_lograte', check_default_parameters={
        'upper': ('no_levels', None), 'lower': ('no_levels', None)})


check_plugin_fortianalyzer_total = CheckPlugin(
    name='fortianalyzer_total', sections=['fortianalyzer'], service_name='FortiAnalyzer Total Log Metrics',
    discovery_function=discover_single, check_function=check_total,
    check_ruleset_name='fortianalyzer_total_lograte', check_default_parameters={
        'upper': ('no_levels', None), 'lower': ('no_levels', None)})


def last_logs(section):
    """
    Build Last Log service items for devices in each ADOM.

    Input:
        section: Parsed FortiAnalyzer data with device names and log timestamps by ADOM.

    Output:
        A dictionary mapping each service item to a (serial, timestamp) pair.
        Serial numbers distinguish duplicate device names within an ADOM.

    """
    data, error = source(section, 'adoms')
    result = {}
    if error:
        return result
    for adom, entry in data.items():
        if not isinstance(entry, dict) or entry.get('error'):
            continue
        logs = entry.get('last_logs', {})
        names = entry.get('device_names', {})
        counts = Counter(names.get(serial, serial) for serial in logs)
        for serial, timestamp in logs.items():
            name = names.get(serial, serial)
            if counts[name] > 1:
                name = f'{name} [{serial}]'
            result[f'{adom} / {name}'] = (serial, timestamp)
    return result


def discover_last_log(params, section):
    """
    Discover Last Log services by matching exact serial numbers regardless of case.

    Input:
        params: Lists of serial numbers to include or exclude. Exclusions take precedence.
        section: Parsed FortiAnalyzer data with device names and log timestamps by ADOM.

    Output:
        Yields one service per matching device. An exclusion list alone selects all
        other devices. Two empty lists yield no services.

    """
    included = {value.strip().upper() for value in params.get('include_serials', []) if value.strip()}
    excluded = {value.strip().upper() for value in params.get('exclude_serials', []) if value.strip()}
    if not included and not excluded:
        return
    for item, (serial, _) in sorted(last_logs(section).items()):
        if serial.upper() not in excluded and (not included or serial.upper() in included):
            yield Service(item=item)


def check_last_log(item, params, section):
    """
    Check the age of the latest log across a device's VDOMs.

    Input:
        item: ADOM and device identifier.
        params: Upper age thresholds in seconds.
        section: Parsed agent data for the registered section.

    Output:
        Log age, CRIT for missing measurements or UNKNOWN for unavailable sources and clock errors.

    """
    record = last_logs(section).get(item)
    if record is None:
        yield Result(state=State.UNKNOWN, summary='Log source unavailable or renamed')
        return
    serial, timestamp = record
    if not timestamp:
        yield Result(state=State.CRIT, summary=f'Log reception DOWN - Last log age: N/A ({serial})')
        return
    now = time.time()
    if timestamp > now:
        yield Result(state=State.UNKNOWN, summary='Last log is in the future, check clock synchronization')
        return
    yield from check_levels(int(now - timestamp), levels_upper=params.get('levels'), metric_name='faz_last_log_age',
                            label='Last log age', render_func=lambda value: f'{value:.0f} s')


check_plugin_fortianalyzer_last_log = CheckPlugin(
    name='fortianalyzer_last_log', sections=['fortianalyzer'], service_name='FortiAnalyzer Last Log %s',
    discovery_function=discover_last_log, check_function=check_last_log,
    discovery_ruleset_name='fortianalyzer_last_log_discovery', discovery_default_parameters={},
    check_ruleset_name='fortianalyzer_last_log', check_default_parameters={'levels': ('fixed', (86400, 86401))})
