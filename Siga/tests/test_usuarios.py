from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))

import Usuarios


class TestUsuarios(unittest.TestCase):
    def setUp(self) -> None:
        self.usuarios: list[dict[str, str]] = []
        Usuarios.definir_senha(self.usuarios, "teste", "frase-de-teste", "Porto de Santos")

    def test_autentica_sem_diferenciar_maiusculas_no_nome(self) -> None:
        usuario = Usuarios.autenticar("TESTE", "frase-de-teste", self.usuarios)
        self.assertIsNotNone(usuario)

    def test_recusa_senha_errada_e_usuario_inexistente(self) -> None:
        self.assertIsNone(Usuarios.autenticar("teste", "Frase-de-teste", self.usuarios))
        self.assertIsNone(Usuarios.autenticar("ninguem", "frase-de-teste", self.usuarios))

    def test_hash_malformado_ou_ausente_nao_autentica(self) -> None:
        for valor in ("", "frase-de-teste", "md5$1$1$1$YQ==$YQ==", "scrypt$x$8$5$YQ==$YQ==",
                      "scrypt$16384$8$5$!!$YQ=="):
            self.assertFalse(Usuarios.verificar_senha("frase-de-teste", valor))
        antigo = [{"nome": "antigo", "senha": "frase-de-teste", "porto": "Porto de Santos"}]
        self.assertIsNone(Usuarios.autenticar("antigo", "frase-de-teste", antigo))

    def test_salt_diferente_por_usuario(self) -> None:
        self.assertNotEqual(Usuarios.gerar_hash("mesma-senha"), Usuarios.gerar_hash("mesma-senha"))

    def test_arquivo_nao_contem_senha(self) -> None:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "usuarios.json")
            Usuarios.salvar_usuarios(self.usuarios, caminho)
            with open(caminho, encoding="utf-8") as f:
                self.assertNotIn("frase-de-teste", f.read())
            self.assertEqual(Usuarios.carregar_usuarios(caminho), self.usuarios)

    def test_trocar_senha_mantem_porto_e_remove_texto_puro(self) -> None:
        self.usuarios[0]["senha"] = "formato-antigo"
        Usuarios.definir_senha(self.usuarios, "teste", "outra-frase")
        self.assertEqual(self.usuarios[0]["porto"], "Porto de Santos")
        self.assertNotIn("senha", self.usuarios[0])
        self.assertIsNone(Usuarios.autenticar("teste", "frase-de-teste", self.usuarios))

    def test_valida_senha_e_porto(self) -> None:
        with self.assertRaises(ValueError):
            Usuarios.definir_senha(self.usuarios, "teste", "curta")
        with self.assertRaises(ValueError):
            Usuarios.definir_senha(self.usuarios, "novo", "sem-porto-definido")

    def test_carregar_arquivo_inexistente(self) -> None:
        self.assertEqual(Usuarios.carregar_usuarios("/nao/existe.json"), [])


if __name__ == "__main__":
    unittest.main()
