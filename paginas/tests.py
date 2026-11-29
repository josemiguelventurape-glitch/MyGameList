from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Amizade, Games, Perfil

User = get_user_model()


class AmigosTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana", password="x")
        self.beto = User.objects.create_user("beto", password="x")
        self.caio = User.objects.create_user("caio", password="x")
        self.jogo = Games.objects.create(
            usuario=self.beto,
            titulo="Hollow Knight",
            ano=2017,
            estudio="Team Cherry",
            genero="Metroidvania",
            status=Games.Status.ZERADO,
        )

    def solicitar(self, de, para):
        self.client.force_login(de)
        return self.client.post(reverse("amigos:solicitar", args=[para.username]))

    def aceitar(self, quem, amizade):
        self.client.force_login(quem)
        return self.client.post(
            reverse("amigos:responder", args=[amizade.pk]), {"acao": "aceitar"}
        )

    def fazer_amigos(self, a, b):
        self.solicitar(a, b)
        self.aceitar(b, Amizade.objects.get())

    def test_fluxo_de_solicitacao(self):
        self.solicitar(self.ana, self.beto)
        am = Amizade.objects.get()
        self.assertEqual(am.status, Amizade.Status.PENDENTE)
        self.assertFalse(Amizade.objects.sao_amigos(self.ana, self.beto))
        self.aceitar(self.beto, am)
        self.assertTrue(Amizade.objects.sao_amigos(self.ana, self.beto))
        self.assertIn(self.ana, Amizade.objects.amigos_de(self.beto))

    def test_so_destinatario_aceita(self):
        self.solicitar(self.ana, self.beto)
        am = Amizade.objects.get()
        self.aceitar(self.caio, am)  # terceiro tenta aceitar
        self.aceitar(self.ana, am)  # remetente tenta se auto-aceitar
        am.refresh_from_db()
        self.assertEqual(am.status, Amizade.Status.PENDENTE)

    def test_solicitacao_cruzada_vira_amizade(self):
        self.solicitar(self.ana, self.beto)
        self.solicitar(self.beto, self.ana)
        self.assertEqual(Amizade.objects.count(), 1)
        self.assertTrue(Amizade.objects.sao_amigos(self.ana, self.beto))

    def test_nao_adiciona_a_si_mesmo(self):
        self.solicitar(self.ana, self.ana)
        self.assertEqual(Amizade.objects.count(), 0)

    def test_amigo_ve_lista_somente_leitura(self):
        self.fazer_amigos(self.ana, self.beto)
        self.client.force_login(self.ana)
        url = reverse("amigos:lista_do_amigo", args=["beto"])
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Hollow Knight")
        for metodo in (self.client.post, self.client.put, self.client.delete):
            self.assertEqual(metodo(url).status_code, 405)
        self.jogo.refresh_from_db()
        self.assertEqual(self.jogo.titulo, "Hollow Knight")
        self.assertEqual(Games.objects.filter(usuario=self.beto).count(), 1)

    def test_estranho_nao_ve_lista(self):
        self.client.force_login(self.caio)
        r = self.client.get(reverse("amigos:lista_do_amigo", args=["beto"]))
        self.assertEqual(r.status_code, 403)

    def test_pendente_nao_libera_lista(self):
        self.solicitar(self.ana, self.beto)
        self.client.force_login(self.ana)
        r = self.client.get(reverse("amigos:lista_do_amigo", args=["beto"]))
        self.assertEqual(r.status_code, 403)

    def test_desfazer_amizade_revoga_acesso(self):
        self.fazer_amigos(self.ana, self.beto)
        self.client.force_login(self.ana)
        self.client.post(reverse("amigos:remover", args=["beto"]))
        r = self.client.get(reverse("amigos:lista_do_amigo", args=["beto"]))
        self.assertEqual(r.status_code, 403)

    # ----- ID do perfil -----

    def test_cada_perfil_tem_id_unico(self):
        codigos = [
            Perfil.objects.get(usuario=u).codigo
            for u in (self.ana, self.beto, self.caio)
        ]
        self.assertTrue(all(len(c) == 6 for c in codigos))
        self.assertEqual(len(set(codigos)), 3)

    def test_adicionar_por_id(self):
        codigo = Perfil.objects.get(usuario=self.beto).codigo
        self.client.force_login(self.ana)
        # aceita minúsculas e o "#" na frente
        self.client.post(
            reverse("amigos:adicionar_por_codigo"), {"codigo": "#" + codigo.lower()}
        )
        am = Amizade.objects.get()
        self.assertEqual((am.de_usuario, am.para_usuario), (self.ana, self.beto))

    def test_id_invalido_nao_cria_amizade(self):
        self.client.force_login(self.ana)
        self.client.post(reverse("amigos:adicionar_por_codigo"), {"codigo": "ZZZZZZ"})
        self.assertEqual(Amizade.objects.count(), 0)

    def test_busca_encontra_por_id(self):
        codigo = Perfil.objects.get(usuario=self.beto).codigo
        self.client.force_login(self.ana)
        r = self.client.get(reverse("amigos:home"), {"q": codigo})
        self.assertContains(r, "beto")

    # ----- Lista do amigo no formato da tela Games -----

    def test_lista_do_amigo_filtra_por_status(self):
        self.fazer_amigos(self.ana, self.beto)
        Games.objects.create(
            usuario=self.beto, titulo="Celeste", ano=2018, estudio="Maddy",
            genero="Plataforma", status=Games.Status.DROPADO,
        )
        self.client.force_login(self.ana)
        url = reverse("amigos:lista_do_amigo", args=["beto"])
        r = self.client.get(url, {"status": "zerado"})
        self.assertContains(r, "Hollow Knight")
        self.assertNotContains(r, "Celeste")
        r = self.client.get(url, {"status": "dropado"})
        self.assertContains(r, "Celeste")
        self.assertNotContains(r, "Hollow Knight")

    def test_lista_do_amigo_nao_mostra_jogos_de_outros(self):
        self.fazer_amigos(self.ana, self.beto)
        Games.objects.create(
            usuario=self.ana, titulo="Jogo da Ana", ano=2020, estudio="X",
            genero="Y", status=Games.Status.ZERADO,
        )
        self.client.force_login(self.ana)
        r = self.client.get(reverse("amigos:lista_do_amigo", args=["beto"]))
        self.assertContains(r, "Hollow Knight")
        self.assertNotContains(r, "Jogo da Ana")

    # ----- Foto de perfil -----

    def _imagem(self, nome="foto.png", formato="PNG", tamanho=(600, 400)):
        buf = BytesIO()
        Image.new("RGB", tamanho, (200, 30, 100)).save(buf, formato)
        return SimpleUploadedFile(nome, buf.getvalue(), content_type="image/png")

    def _editar(self, **dados):
        self.client.force_login(self.ana)
        return self.client.post(reverse("amigos:editar_perfil"), dados)

    def test_upload_de_foto_vira_quadrado_256(self):
        self._editar(bio="oi", nova_foto=self._imagem())
        perfil = Perfil.objects.get(usuario=self.ana)
        self.assertTrue(perfil.foto)
        self.assertIsNotNone(perfil.foto_em)
        r = self.client.get(reverse("amigos:foto", args=["ana"]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/jpeg")
        img = Image.open(BytesIO(r.content))
        self.assertEqual(img.size, (256, 256))

    def test_arquivo_que_nao_e_imagem_e_recusado(self):
        falso = SimpleUploadedFile("x.png", b"isso nao e imagem", content_type="image/png")
        self._editar(bio="oi", nova_foto=falso)
        self.assertFalse(Perfil.objects.get(usuario=self.ana).foto)

    def test_remover_foto(self):
        self._editar(bio="", nova_foto=self._imagem())
        self._editar(bio="", remover_foto="on")
        perfil = Perfil.objects.get(usuario=self.ana)
        self.assertFalse(perfil.foto)
        self.assertIsNone(perfil.foto_em)
        r = self.client.get(reverse("amigos:foto", args=["ana"]))
        self.assertEqual(r.status_code, 404)

    def test_foto_exige_login_mas_outros_usuarios_veem(self):
        self._editar(bio="", nova_foto=self._imagem())
        self.client.logout()
        r = self.client.get(reverse("amigos:foto", args=["ana"]))
        self.assertEqual(r.status_code, 302)  # redireciona para o login
        self.client.force_login(self.caio)
        r = self.client.get(reverse("amigos:foto", args=["ana"]))
        self.assertEqual(r.status_code, 200)
