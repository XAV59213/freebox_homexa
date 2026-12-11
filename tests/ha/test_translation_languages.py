"""German, Italian and Dutch translations match English keys and placeholders."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'custom_components' / 'freebox_homexa'
PLACEHOLDER = re.compile(r'\{(\w+)\}')


def _flat(data, prefix=''):
    out = {}
    for key, value in data.items():
        dotted = f'{prefix}.{key}' if prefix else key
        if isinstance(value, dict):
            out.update(_flat(value, dotted))
        else:
            out[dotted] = value
    return out


def _load(name):
    return json.loads((ROOT / name).read_text())


def test_de_it_nl_match_english_keys_and_placeholders():
    """de, it and nl have the same key set and placeholders as en.json.

    en.json is also compared with strings.json and fr.json so a key present
    in the reference files cannot be missing from the new languages.
    """
    english = _flat(_load('translations/en.json'))
    reference = _flat(_load('strings.json'))
    french = _flat(_load('translations/fr.json'))
    assert set(english) == set(reference) == set(french)
    for code in ('de', 'it', 'nl'):
        translated = _flat(_load(f'translations/{code}.json'))
        assert set(translated) == set(english)
        for key, value in translated.items():
            assert isinstance(value, str)
            assert set(PLACEHOLDER.findall(value)) == set(PLACEHOLDER.findall(english[key]))
            assert '<' not in value
            assert value == value.strip()
