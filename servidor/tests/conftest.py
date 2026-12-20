"""Os cartuchos de teste sao minusculos (poucos tokens): sem minimo, para nao sumirem da biblioteca.
Os testes do minimo (pequenos demais para ser jogo) ligam o minimo com create_app({"MIN_TOKENS": ...})."""
import os

os.environ["PICO_MIN_TOKENS"] = "0"
