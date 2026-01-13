"""
Tests d'integració per a GICAR Login Tester.
Aquests tests verifiquen l'orquestració completa del flux de proves,
utilitzant un navegador real però interceptant les peticions de xarxa
per simular respostes i evitar dependències externes.
"""

import pytest
import pandas as pd
from pathlib import Path

from playwright_automation import run_login_tests

@pytest.fixture
def sample_excel_file(tmp_path: Path) -> Path:
    """Crea un fitxer Excel de mostra per als tests."""
    file_path = tmp_path / "input_test.xlsx"
    data = {
        'id': ['TEST_01', 'TEST_02', 'TEST_03'],
        'nom aplicació': ['App GICAR OK', 'App No GICAR', 'App GICAR Fallida'],
        'url': ['http://gicar-ok.test', 'http://no-gicar.test', 'http://gicar-fail.test'],
        'autenticació': ['gicar', 'local', 'gicar'],
        'resultat': ['', '', '']
    }
    df = pd.DataFrame(data)
    df.to_excel(file_path, index=False)
    return file_path

@pytest.mark.asyncio
async def test_run_login_tests_orchestration(page, sample_excel_file: Path):
    """
    Testa l'orquestració de run_login_tests, simulant respostes de xarxa.
    Verifica que:
    1. Llegeix correctament l'Excel.
    2. Executa un test per cada fila.
    3. Retorna els estats correctes (OK, SKIPPED, NOK) segons la simulació.
    """
    # Simular pàgina de login GICAR vàlida
    await page.route("http://gicar-ok.test", lambda route: route.fulfill(
        status=200,
        content_type="text/html",
        body='''
            <html><body>
                <input name="username" id="userInput" />
                <input type="password" id="passwordInput" />
                <button type="submit" id="submitButton">Entrar</button>
            </body></html>
        '''
    ))
    # Simular una navegació post-login exitosa
    await page.route("**/", lambda route: route.fulfill(status=200, body="Login OK!"))

    # Simular pàgina sense formulari GICAR
    await page.route("http://no-gicar.test", lambda route: route.fulfill(
        status=200,
        content_type="text/html",
        body="<html><body><h1>Pàgina sense login</h1></body></html>"
    ))

    # Simular pàgina GICAR que falla el login (no canvia de pàgina)
    await page.route("http://gicar-fail.test", lambda route: route.fulfill(
        status=200,
        content_type="text/html",
        body='''
            <html><body>
                <p>Credencials incorrectes</p>
                <input name="username" id="userInput" />
                <input type="password" id="passwordInput" />
                <button type="submit" id="submitButton">Entrar</button>
            </body></html>
        '''
    ))

    results, metadata = await run_login_tests(sample_excel_file)

    assert len(results) == 3
    assert results[0].login_status == "OK"
    assert results[1].login_status == "SKIPPED"  # No és GICAR
    assert results[2].login_status == "NOK"

@pytest.mark.asyncio
async def test_run_login_tests_with_filter(page, sample_excel_file: Path):
    """
    Verifica que el filtratge de proves per paraula clau funciona correctament.
    """
    # Simular una resposta genèrica per a qualsevol URL, ja que només ens interessa el recompte
    await page.route("**/*", lambda route: route.fulfill(
        status=200,
        content_type="text/html",
        body="<html><body>Pàgina de test</body></html>"
    ))

    # 1. Filtrar per nom d'aplicació
    results_app, _ = await run_login_tests(sample_excel_file, filter_keyword="GICAR OK")
    assert len(results_app) == 1
    assert results_app[0].test_id == "TEST_01"

    # 2. Filtrar per ID
    results_id, _ = await run_login_tests(sample_excel_file, filter_keyword="TEST_03")
    assert len(results_id) == 1
    assert results_id[0].nom_aplicacio == "App GICAR Fallida"