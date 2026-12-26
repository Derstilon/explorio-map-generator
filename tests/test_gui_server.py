import json
import socket
import threading
import urllib.error
import urllib.request
from urllib.parse import urlparse

import pytest

from gui import derive_params, make_server
from main import PRODUCTIONS


@pytest.fixture(scope='module')
def base_url():
    server = make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f'http://127.0.0.1:{server.server_address[1]}'
    server.shutdown()
    server.server_close()


def get(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.status, response.headers['Content-Type'], response.read()


def test_derive_params_defaults_and_parsing():
    assert derive_params({}) == {'seed': 0, 'steps': 9, 'weights': {name: 1.0 for name in PRODUCTIONS},
                                 'environment_biomes': True, 'encounter_biomes': True}
    params = derive_params({'seed': ['7'], 'steps': ['3'], 'w_P1a': ['0'], 'env': ['0']})
    assert params['seed'] == 7 and params['steps'] == 3 and params['weights']['P1a'] == 0
    assert params['environment_biomes'] is False


ALL_ZERO = {f'w_{name}': ['0'] for name in PRODUCTIONS}


@pytest.mark.parametrize('query', [{'steps': ['-1']}, {'steps': ['999']}, ALL_ZERO,
                                   {'w_P1a': ['-2']}, {'seed': ['abc']}, {'w_P1a': ['inf']}, {'w_P1a': ['nan']},
                                   {**ALL_ZERO, 'w_P1a': ['1e309'], 'w_P2a': ['1e309']}])
def test_derive_params_rejects_bad_input(query):
    with pytest.raises(ValueError):
        derive_params(query)


def test_page_and_vendored_scripts_are_served(base_url):
    status, content_type, body = get(f'{base_url}/')
    assert status == 200 and content_type.startswith('text/html') and b'app.js' in body
    for path in ('/app.js', '/common.js', '/archetypes.html', '/archetypes.js', '/circle-plan.js',
                 '/style.css', '/vendor/cytoscape-3.30.4.min.js', '/vendor/dagre-0.8.5.min.js'):
        assert get(base_url + path)[0] == 200


def test_paths_outside_web_root_are_refused(base_url):
    with pytest.raises(urllib.error.HTTPError) as error:
        get(f'{base_url}/../main.py')
    assert error.value.code == 404


def test_api_derive_returns_frames(base_url):
    status, content_type, body = get(f'{base_url}/api/derive?seed=42&steps=5')
    payload = json.loads(body)
    assert status == 200 and content_type == 'application/json'
    assert payload['seed'] == 42 and payload['productions_applied'] == 5
    assert payload['frames'][0]['title'] == 'Seed graph'


@pytest.mark.parametrize('query, mentions', [('steps=-3', 'steps'), ('w_P1a=inf', 'finite'), ('w_P1a=nan', 'finite')])
def test_api_derive_reports_bad_parameters(base_url, query, mentions):
    with pytest.raises(urllib.error.HTTPError) as error:
        get(f'{base_url}/api/derive?{query}')
    assert error.value.code == 400 and mentions in json.loads(error.value.read())['error']


def test_api_productions_lists_names_and_descriptions(base_url):
    productions = json.loads(get(f'{base_url}/api/productions')[2])
    assert [production['name'] for production in productions] == list(PRODUCTIONS)
    assert all(production['description'] and production['role'] for production in productions)


def test_api_archetypes_lists_all_combinations(base_url):
    archetypes = json.loads(get(f'{base_url}/api/archetypes')[2])
    assert len(archetypes) == 96
    assert all(archetype['name'] and archetype['play_pattern'] for archetype in archetypes)


def test_api_complexities_lists_the_catalogue(base_url):
    complexities = json.loads(get(f'{base_url}/api/complexities')[2])
    assert {entry['status'] for entry in complexities} == {'implemented', 'proposed'}
    assert all(entry['name'] and entry['play_pattern'] for entry in complexities)


@pytest.mark.parametrize('path', ['/api/productions', '/api/archetypes', '/api/complexities', '/api/derive?steps=1', '/'])
def test_a_request_gets_one_response(base_url, path):
    address = urlparse(base_url)
    with socket.create_connection((address.hostname, address.port), timeout=30) as connection:
        connection.sendall(f'GET {path} HTTP/1.0\r\n\r\n'.encode())
        received = b''.join(iter(lambda: connection.recv(65536), b''))
    assert received.count(b'HTTP/1.0 ') == 1
