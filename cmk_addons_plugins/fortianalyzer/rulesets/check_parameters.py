"""
Threshold rules for FortiAnalyzer checks.
"""
from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue, DictElement, Dictionary, Float, Integer, LevelDirection, LevelsType, List, Percentage,
    SimpleLevels, SingleChoice, SingleChoiceElement, String, validators,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, Topic, DiscoveryParameters, HostAndItemCondition, HostCondition


def utilization(title):
    """
    Build the Checkmk configuration form for utilization.

    Input:
        title: Title displayed in the configuration form.

    Output:
        Required DictElement containing percentage warning and critical levels.

    """
    return DictElement(required=True, parameter_form=SimpleLevels[float](
        title=Title(title), form_spec_template=Percentage(), level_direction=LevelDirection.UPPER,
        prefill_fixed_levels=DefaultValue((80.0, 90.0))))


def license_form():
    """
    Build the Checkmk configuration form for license.

    Input:
        None.

    Output:
        Dictionary form specification with defaults and validation rules.

    """
    return Dictionary(elements={'levels': utilization('Device license utilization')})


def resource_form():
    """
    Build the Checkmk configuration form for resource.

    Input:
        None.

    Output:
        Dictionary form specification with defaults and validation rules.

    """
    return Dictionary(elements={
        'cpu': utilization('CPU average'), 'memory': utilization('Memory utilization'),
        'disk': utilization('Disk utilization'),
        'memory_unit': DictElement(required=True, parameter_form=SingleChoice(
            title=Title('Unit of memory_used and memory_total in API response'),
            help_text=Help('Verify this unit against your FortiAnalyzer firmware. Percentages are not converted.'),
            elements=[SingleChoiceElement(name='bytes', title=Title('Bytes')),
                      SingleChoiceElement(name='kib', title=Title('KiB')),
                      SingleChoiceElement(name='mib', title=Title('MiB')),
                      SingleChoiceElement(name='gb', title=Title('GB (decimal)')),
                      SingleChoiceElement(name='gib', title=Title('GiB (binary)'))], prefill=DefaultValue('kib'))),
    })


def support_form():
    """
    Build the Checkmk configuration form for support.

    Input:
        None.

    Output:
        Dictionary form specification with defaults and validation rules.

    """
    return Dictionary(elements={
        'expiry': DictElement(required=True, parameter_form=SimpleLevels[int](
            title=Title('Remaining support lifetime'), form_spec_template=Integer(unit_symbol='days'),
            level_direction=LevelDirection.LOWER, prefill_fixed_levels=DefaultValue((30, 14)))),
        'valid_statuses': DictElement(parameter_form=List(
            title=Title('API status values indicating valid support'), element_template=String(),
            help_text=Help('Default valid values: valid, active, licensed, ok. Configuring this list replaces these defaults. Unknown and undocumented numeric statuses remain UNKNOWN. Add the numeric value as a string only after verifying its meaning for your firmware.'))),
    })


rule_spec_fortianalyzer_license = CheckParameters(
    name='fortianalyzer_license', title=Title('FortiAnalyzer device license utilization'),
    topic=Topic.NETWORKING, parameter_form=license_form, condition=HostCondition())
rule_spec_fortianalyzer_resources = CheckParameters(
    name='fortianalyzer_resources', title=Title('FortiAnalyzer resources'),
    topic=Topic.NETWORKING, parameter_form=resource_form, condition=HostCondition())
rule_spec_fortianalyzer_support = CheckParameters(
    name='fortianalyzer_support', title=Title('FortiAnalyzer support expiration'),
    topic=Topic.NETWORKING, parameter_form=support_form, condition=HostCondition())


def migrate_lograte(value):
    """
    Remove the manual retention setting now that the ADOM supplies the archive target.

    Input:
        value: Stored log rate rule parameters.

    Output:
        A copy of the dictionary without retention_days. Other input types pass through unchanged.

    """
    if not isinstance(value, dict):
        return value
    return {key: setting for key, setting in value.items() if key != 'retention_days'}


def lograte_form():
    """
    Build the Checkmk configuration form for log rate.

    Input:
        None.

    Output:
        Dictionary form specification with defaults and validation rules.

    """
    elements = {
        'volume_levels': DictElement(parameter_form=SimpleLevels[float](
            title=Title('Upper levels on daily log volume (SSH)'), form_spec_template=Float(unit_symbol='GB/day'),
            level_direction=LevelDirection.UPPER, prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=DefaultValue((20.0, 25.0)))),
        'upper': DictElement(required=True, parameter_form=SimpleLevels[float](
            title=Title('Upper levels on log rate'), form_spec_template=Float(unit_symbol='logs/s'),
            level_direction=LevelDirection.UPPER, prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=DefaultValue((10000.0, 20000.0)))),
        'lower': DictElement(required=True, parameter_form=SimpleLevels[float](
            title=Title('Lower levels on log rate'), form_spec_template=Float(unit_symbol='logs/s'),
            level_direction=LevelDirection.LOWER, prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=DefaultValue((10.0, 1.0)))),
    }
    return Dictionary(elements=elements, migrate=migrate_lograte)


rule_spec_fortianalyzer_adom_lograte = CheckParameters(
    name='fortianalyzer_adom_lograte', title=Title('FortiAnalyzer ADOM log metrics'),
    topic=Topic.NETWORKING, parameter_form=lograte_form,
    condition=HostAndItemCondition(item_title=Title('ADOM')))
rule_spec_fortianalyzer_total_lograte = CheckParameters(
    name='fortianalyzer_total_lograte', title=Title('FortiAnalyzer total log metrics'),
    topic=Topic.NETWORKING, parameter_form=lograte_form, condition=HostCondition())


def logvolume_form():
    """
    Build the Checkmk configuration form for log volume.

    Input:
        None.

    Output:
        Dictionary form specification with defaults and validation rules.

    """
    return Dictionary(elements={
        'levels': DictElement(required=True, parameter_form=SimpleLevels[float](
            title=Title('Daily log volume'), form_spec_template=Float(unit_symbol='GB/day'),
            level_direction=LevelDirection.UPPER, prefill_levels_type=DefaultValue(LevelsType.NONE),
            prefill_fixed_levels=DefaultValue((20.0, 25.0)))),
    })


rule_spec_fortianalyzer_adom_logvolume = CheckParameters(
    name='fortianalyzer_adom_logvolume', title=Title('FortiAnalyzer ADOM daily log volume'),
    topic=Topic.NETWORKING, parameter_form=logvolume_form,
    condition=HostAndItemCondition(item_title=Title('ADOM')))
rule_spec_fortianalyzer_total_logvolume = CheckParameters(
    name='fortianalyzer_total_logvolume', title=Title('FortiAnalyzer total daily log volume'),
    topic=Topic.NETWORKING, parameter_form=logvolume_form, condition=HostCondition())


def adom_archive_discovery_form():
    """
    Build the Checkmk form for ADOM archive retention discovery.

    Input:
        None.

    Output:
        A Dictionary form to select all monitored ADOMs or include or exclude named ADOMs.

    """
    return Dictionary(elements={
        'mode': DictElement(required=True, parameter_form=SingleChoice(
            title=Title('ADOM selection'),
            elements=[
                SingleChoiceElement(name='all', title=Title('All monitored ADOMs')),
                SingleChoiceElement(name='include', title=Title('Only listed ADOMs')),
                SingleChoiceElement(name='exclude', title=Title('All monitored ADOMs except listed ADOMs')),
            ], prefill=DefaultValue('all'))),
        'adoms': DictElement(parameter_form=List(
            title=Title('ADOM names'),
            help_text=Help('Use exact, case-sensitive names. Both list modes require at least one name '
                           'to discover services. All monitored ADOMs ignores this list.'),
            element_template=String(custom_validate=(validators.LengthInRange(min_value=1),)))),
    })


rule_spec_fortianalyzer_adom_archive_discovery = DiscoveryParameters(
    name='fortianalyzer_adom_archive_discovery', title=Title('FortiAnalyzer ADOM Archive Retention Discovery'),
    topic=Topic.NETWORKING, parameter_form=adom_archive_discovery_form)


def last_log_discovery_form():
    """
    Build the Checkmk form for Last Log service discovery.

    Input:
        None.

    Output:
        A Dictionary form with lists of device serial numbers to include or exclude.

    """
    return Dictionary(elements={
        'include_serials': DictElement(parameter_form=List(
            title=Title('Include only these serial numbers'),
            help_text=Help('Without serial filters no Last Log services are discovered. Matches are exact and case-insensitive.'),
            element_template=String(custom_validate=(validators.LengthInRange(min_value=1),)))),
        'exclude_serials': DictElement(parameter_form=List(
            title=Title('Exclude these serial numbers'),
            help_text=Help('An exclusion list alone selects all other devices. Exclusions take precedence.'),
            element_template=String(custom_validate=(validators.LengthInRange(min_value=1),)))),
    })


rule_spec_fortianalyzer_last_log_discovery = DiscoveryParameters(
    name='fortianalyzer_last_log_discovery', title=Title('FortiAnalyzer last log discovery'),
    topic=Topic.NETWORKING, parameter_form=last_log_discovery_form)


def last_log_form():
    """
    Build the Checkmk configuration form for last log age.

    Input:
        None.

    Output:
        Dictionary form with upper age thresholds in seconds.

    """
    return Dictionary(elements={
        'levels': DictElement(required=True, parameter_form=SimpleLevels[int](
            title=Title('Last log age'), form_spec_template=Integer(unit_symbol='s'),
            level_direction=LevelDirection.UPPER, prefill_levels_type=DefaultValue(LevelsType.FIXED),
            prefill_fixed_levels=DefaultValue((86400, 86401)))),
    })


rule_spec_fortianalyzer_last_log = CheckParameters(
    name='fortianalyzer_last_log', title=Title('FortiAnalyzer last log age'),
    topic=Topic.NETWORKING, parameter_form=last_log_form,
    condition=HostAndItemCondition(item_title=Title('ADOM / device name')))
