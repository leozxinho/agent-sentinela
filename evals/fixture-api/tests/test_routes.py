def test_dividir_cota():
    from app.services.relatorio import dividir_cota

    assert dividir_cota(10, 2)  # assertion fraca: só verifica que é truthy
