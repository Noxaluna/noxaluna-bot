from test_io import Offline, net, patch, Path, json, os


class Steam(Offline):
    def setUp(self):
        super().setUp()
        from steam import noxaluna_bot as s
        self.s = s
        item = dict(id=42, name="Demo", discount_percent=60, original_price=100, final_price=40)
        for name, value in dict(ofertas=[item], gratis=[], eventos=[], estado_steam={}, detalles={}).items():
            self.enterContext(patch.object(s, name, return_value=value))

    def test_default_dry(self):
        os.environ.pop("DRY_RUN")
        os.environ.pop("DISCORD_BOT_TOKEN")
        self.assertEqual(self.s.main(),0)
        self.post.assert_not_called()
        self.assertFalse(list(Path().iterdir()))

    def test_missing(self):
        os.environ.pop("INIT_HISTORY")
        self.assertEqual(self.s.main(),1)
        os.environ.pop("DISCORD_BOT_TOKEN")
        self.assertEqual(self.s.main(),1)
        self.post.assert_not_called()

    def test_corrupt(self):
        Path("historial.json").write_text("[")
        self.assertEqual(self.s.main(),1)
        self.post.assert_not_called()

    def test_sections(self):
        self.s.eventos.side_effect = TimeoutError("dummy-private")
        self.assertEqual(self.s.main(),20)
        self.assertEqual(self.s.main(),20)
        self.post.assert_called_once()
        payload=self.post.call_args.args[2]
        self.assertEqual(payload["content"],self.s.mencion("ofertas")["content"])
        self.assertEqual(payload["embeds"][0]["author"]["name"], "Juego Hispano · Ofertas")
        self.assertEqual(payload["embeds"][0]["color"],0x7B2CBF)

    def test_channels(self):
        self.s.gratis.return_value=[dict(self.s.ofertas.return_value[0],discount_percent=100)]*2
        self.s.eventos.return_value=[dict(gid=3,title="Fest",url="https://example.invalid")]
        net.save("historial.json",[{"clave":"estado:ok"}])
        self.s.estado_steam.return_value={"Tienda":False}
        self.assertEqual(self.s.main(),0)
        self.assertEqual([c.args[2]["content"] for c in self.post.call_args_list],
                         [self.s.mencion(k)["content"] for k in ("ofertas","gratis","eventos","estado")])

    def test_partial(self):
        self.s.gratis.return_value=[dict(self.s.ofertas.return_value[0],discount_percent=100)]
        self.post.side_effect=lambda *a: self.ok(*a) if self.post.call_count==1 else (_ for _ in ()).throw(TimeoutError())
        self.assertEqual(self.s.main(),20)
        self.assertEqual(self.s.main(),20)
        self.assertEqual(self.post.call_count,2)
        self.assertEqual(net.load("historial.json",list)[0]["clave"],"oferta:42:60:None")

    def test_forbidden(self):
        self.s.eventos.return_value=[dict(gid=3,title="Fest",url="https://example.invalid")]
        self.post.side_effect=lambda *a: (403, {}, {}) if self.post.call_count==1 else self.ok(*a)
        self.assertEqual(self.s.main(),20)
        self.assertEqual(net.load("historial.json",list)[0]["clave"],"evento:3")
