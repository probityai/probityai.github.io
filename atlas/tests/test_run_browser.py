"""Meaningful projection and refusal controls for retained-record navigation."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("run_browser", ROOT / "tools/run_browser.py")
browser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser)
naming_spec = importlib.util.spec_from_file_location("naming", ROOT / "tools/naming.py")
naming = importlib.util.module_from_spec(naming_spec)
naming_spec.loader.exec_module(naming)


def listing(*ids):
    return naming.parse({"records": {"named": list(ids)}, "filed_runs": {"named": []}})


EVERY = listing("outside-receipt", "future-record")


def fixture():
    return {"records": [{"id": "outside-receipt", "evidenceClaim": "public-fixture-check", "reviewState": "retained", "roles": {"runner": "outside-reported", "independentOperation": "not-established"}, "limits": ["No external effect claim"], "claimResults": [{"claim": "bytes", "result": "pass"}, {"claim": "custody", "result": "not-exercised"}, {"claim": "policy", "result": "fail"}], "report": "../experiments/example/report.json", "provenance": "../experiments/example/provenance.json", "contract": "https://github.com/example/tool/blob/0123456789abcdef/README.md"}]}


def test_literal_projection_retains_mixed_results_roles_and_originals():
    data = fixture(); original = copy.deepcopy(data)
    result = browser.markdown(data, EVERY)
    assert '| bytes | pass |' in result
    assert '| policy | fail |' in result
    assert '| custody | not-exercised |' in result
    assert '| independentOperation | not-established |' in result
    assert '[Report](experiments/example/report.json)' in result
    assert data == original
    assert 'data-results="fail not-exercised pass"' in result


def test_present_register_ids_and_each_source_claim_survive_projection():
    data = json.loads((ROOT / "data/lab-register.json").read_bytes())
    result = browser.markdown(data, listing(*(r["id"] for r in data["records"])))
    assert result.count('::: {.run-record ') == len(data['records'])
    assert 'run-withheld' not in result
    for record in data['records']:
        assert f'{{#record-{record["id"]}}}' in result
        for claim in record['claimResults']:
            assert f'| {browser.text(claim["claim"])} | {claim["result"]} |' in result
        for limit in record['limits']:
            assert browser.text(limit) in result


def test_new_record_and_new_result_token_need_no_hardcoded_count_or_grade():
    data = fixture(); extra = copy.deepcopy(data['records'][0]); extra['id'] = 'future-record'
    extra['claimResults'] = [{'claim': 'new-control', 'result': 'unresolved'}]
    data['records'].append(extra)
    result = browser.markdown(data, EVERY)
    assert result.count('::: {.run-record ') == 2
    assert '<option value="unresolved">unresolved</option>' in result
    assert '| new-control | unresolved |' in result


@pytest.mark.parametrize('destination', ['javascript:alert(1)', '//evil.example/file', '../..//escape', '../x/../../escape', '../x\\escape', '../x"onclick="bad', '../x)bad', '/outside', '../x/%2e%2e/%2e%2e/escape', '../x%2fescape', '../javascript:alert', '../data:text/html', '../https:outside.example', '../mailto:operator@example.org'])
def test_unsafe_or_ambiguous_record_links_refuse(destination):
    with pytest.raises(ValueError): browser.destination(destination)


def test_untrusted_text_cannot_become_markup_link_or_extra_table_cell():
    data = fixture(); data['records'][0]['roles']['runner'] = '<script>alert(1)</script> | [fake](javascript:alert(1))'
    result = browser.markdown(data, EVERY)
    assert '<script>' not in result
    assert '&#124;' in result
    assert '\\[fake\\]\\(javascript:alert\\(1\\)\\)' in result


@pytest.mark.parametrize('change', [lambda d: d['records'].append(copy.deepcopy(d['records'][0])), lambda d: d['records'][0].update(id='x" onload="bad'), lambda d: d['records'][0]['claimResults'][0].update(result=True), lambda d: d['records'][0]['claimResults'][0].update(result='pass" onclick="bad'), lambda d: d['records'][0]['roles'].update(runner=False)])
def test_bad_id_result_or_role_shape_refuses(change):
    data = fixture(); change(data)
    with pytest.raises(ValueError): browser.markdown(data, EVERY)


def test_committed_naming_lists_named_records_and_counts_the_rest():
    data = json.loads((ROOT / "data/lab-register.json").read_bytes())
    rule = naming.load()
    shown = [r for r in data["records"] if rule.record(r["id"])]
    hidden = [r for r in data["records"] if not rule.record(r["id"])]
    result = browser.markdown(data)
    assert result.count('::: {.run-record ') == len(shown)
    for record in shown:
        assert f'{{#record-{record["id"]}}}' in result
    for record in hidden:
        assert record["id"] not in result
    if hidden:
        assert f'{len(hidden)} further records concern a source' in result


def test_unlisted_record_is_counted_not_named_and_still_validated():
    data = fixture(); extra = copy.deepcopy(data['records'][0]); extra['id'] = 'small-project-run'
    extra['roles'] = {'runner': 'small-project-maintainer'}
    data['records'].append(extra)
    result = browser.markdown(data, listing('outside-receipt'))
    assert result.count('::: {.run-record ') == 1
    assert 'small-project' not in result
    assert '1 further record concerns a source that does not meet the naming rule' in result
    nothing = browser.markdown(data, listing())
    assert nothing.count('::: {.run-record ') == 0
    assert '2 records concern a source' in nothing
    extra['claimResults'][0]['result'] = 'pass" onclick="bad'
    with pytest.raises(ValueError): browser.markdown(data, listing('outside-receipt'))


def test_unlisted_record_results_do_not_reach_the_filter_options():
    data = fixture(); extra = copy.deepcopy(data['records'][0]); extra['id'] = 'small-project-run'
    extra['claimResults'] = [{'claim': 'x', 'result': 'only-hidden'}]
    data['records'].append(extra)
    assert 'only-hidden' not in browser.markdown(data, listing('outside-receipt'))
