"""
Local appliance ports from JSON-RPC configuration and faceplate counters.
"""
import ipaddress
import re

from cmk.agent_based.v2 import (
    CheckPlugin, GetRateError, Metric, Result, Service, State, get_rate, get_value_store, render,
)


def port_state(value):
    """
    Normalize verbose administrative states and faceplate link flags.

    Input:
        value: Administrative state or link indication returned by the API.

    Output:
        Lowercase link state or unknown for unrecognized values.

    """
    token = str(value).strip().lower()
    if token in ('up', 'enable', 'enabled', 'true', '1', '16'):
        return 'up'
    if token in ('down', 'disable', 'disabled', 'false', '0'):
        return 'down'
    return 'unknown'


def discover_interfaces(section):
    """
    Discover active physical and logical ports for admin sessions only.

    Input:
        section: Collected appliance data with optional faceplate information.

    Output:
        Yields active ports, or administratively enabled ports if link data is unavailable.

    """
    interfaces = section.get('interfaces', {})
    if section.get('authentication') == 'token' or interfaces.get('config_only'):
        return
    ports = interfaces.get('data', {})
    has_links = any('up' in port for port in ports.values())
    for name, row in ports.items():
        if port_state(row.get('status')) == 'down':
            continue
        if port_state(row.get('up')) == 'up' or (
                not has_links and port_state(row.get('status')) == 'up'):
            yield Service(item=name)


def check_interfaces(item, section):
    """
    Report admin-session port state and calculate rates from successive API observations.

    Input:
        item: Local interface name.
        section: Appliance snapshot with Unix sample time in seconds and cumulative counters.

    Output:
        Yields results and available rates in bits or packets per second and load in percent.

    """
    interfaces = section.get('interfaces', {})
    row = interfaces.get('data', {}).get(item)
    if not row:
        yield Result(state=State.UNKNOWN, summary='Interface missing from API response')
        return
    admin = port_state(row.get('status'))
    link = port_state(row.get('up'))
    states = {'up': State.OK, 'down': State.CRIT, 'unknown': State.UNKNOWN}
    yield Result(state=states[admin], summary=f'Admin: {admin}')
    yield Result(state=states[link], summary=f'Link: {link}')
    address = row.get('ip')
    mask = row.get('mask')
    if isinstance(address, list):
        address, mask = address[:2] if len(address) >= 2 else (None, None)
    if address and mask:
        try:
            address = str(ipaddress.ip_interface(f'{address}/{mask}'))
        except ValueError:
            address = None
    configured = row.get('speed')
    if configured == 0:
        configured = 'Auto'
    speed = str(row.get('bandwidth') or configured or '').strip()
    kind = row.get('type')
    for label, value in (
        ('Alias', row.get('alias') or row.get('description')),
        ('Type', 'Physical' if str(kind) == '1' else kind),
        ('Address', address if address != '0.0.0.0/0' else None),
        ('MAC', row.get('mac') or row.get('macaddr')),
        ('Speed' if row.get('bandwidth') else 'Configured speed', speed),
    ):
        if value:
            yield Result(state=State.OK, summary=f'{label}: {value}')
    if link != 'up' or admin == 'down':
        return
    match = re.match(r'([0-9]+(?:\.[0-9]+)?)\s*([kmg]?)b(?:it/|p)s\b', speed, re.I)
    capacity = None
    if match and row.get('bandwidth'):
        capacity = float(match[1]) * {'': 1, 'k': 1e3, 'm': 1e6, 'g': 1e9}[match[2].lower()] or None
    store = get_value_store()
    waiting = False
    for key, label, suffix in (('received', 'In', 'in'), ('sent', 'Out', 'out'),
                               ('rx_packets', 'RX packets', 'rx_packets'),
                               ('tx_packets', 'TX packets', 'tx_packets')):
        counter = row.get(key)
        if not re.fullmatch('[0-9]+', str(counter)):
            if key in ('received', 'sent'):
                yield Result(state=State.UNKNOWN, summary=f'{label}: counter unavailable')
            continue
        try:
            rate = get_rate(store, key, interfaces['sampled'], int(counter), raise_overflow=True)
        except GetRateError:
            waiting = True
            continue
        if key in ('received', 'sent'):
            bits = rate * 8
            yield Metric('faz_if_' + suffix + '_bps', bits, boundaries=(0, capacity))
            summary = f'{label}: {render.networkbandwidth(rate)}'
            if capacity:
                usage = 100 * bits / capacity
                yield Metric('faz_if_' + suffix + '_usage', usage, boundaries=(0, 100))
                summary += f' ({usage:.2f}%)'
        else:
            yield Metric('faz_if_' + suffix, rate, boundaries=(0, None))
            summary = f'{label}: {rate:.2f}/s'
        yield Result(state=State.OK, summary=summary)
    if waiting:
        yield Result(state=State.OK, summary='Waiting for next counter sample')


check_plugin_fortianalyzer_interfaces = CheckPlugin(
    name='fortianalyzer_interfaces', sections=['fortianalyzer'], service_name='FortiAnalyzer Interface %s',
    discovery_function=discover_interfaces, check_function=check_interfaces)
