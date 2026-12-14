"""畫坊（studio.py；Joy 2026-11-01「一步到位」、審圖選 Claude）：抓等圖的單、畫、切、審，不過照意見改、最多三張，過了照管理者上傳那一條收
（到齊了變待審），還是不過停手寫在訂單上、管理者按「再畫一次」重來；畫的時候訂單被退回就不收。自建形象先畫定裝照、十張照它畫同一個人。
生圖與審圖都是假的（不叫外部服務、不花錢）。"""
from __future__ import annotations

import pytest
from test_looks import _game
from test_looks_moves import ART, BUDDHA, _admin, _art, on  # noqa: F401  fixture

from tianxia.features.looks import actions, moves, orders, studio
from tianxia.wallet import Wallet

SHEET = {s: orders.reference(actions.WEB_IMG, s).read_bytes() for s in orders.SHEETS}  # 斗笠小子那一套：格數對的現成圖


class Painter:
    def __init__(self):
        self.calls: list[tuple[str, int]] = []

    def paint(self, prompt, images, aspect, size):
        self.calls.append((prompt, len(images)))
        return b"raw"


class Critic:
    def __init__(self, verdicts=()):
        self.verdicts, self.seen = list(verdicts), []

    def review(self, checklist, image, refs):
        self.seen.append(checklist)
        return self.verdicts.pop(0) if self.verdicts else studio.Verdict(True)


def cut(job, raw):
    """假的切圖：絕招那幾樣回一張小的去背圖，形象回那一張格數對的現成圖，定裝照原樣。"""
    return ART if job.kind == "move" else raw if job.slot == studio.PORTRAIT else SHEET[job.slot]


def _tick(game, painter, critic, **kw):
    return studio.tick(game.content, game.world, actions.image_root(game), actions.WEB_IMG, painter, critic, cut, **kw)


def _move_order(on, game):
    _art(game)
    actions.order_move(game, BUDDHA, "move-ref-001")
    return actions.view(game)["moves"]["list"][0]["id"]


def test_a_move_gets_both_drawings_and_waits_for_the_admin(on):
    game = _game(on)
    pid = _move_order(on, game)
    painter, critic = Painter(), Critic()
    lines = _tick(game, painter, critic)
    assert lines == [f"#{pid} 大佛 收了"] and "「大佛」" in painter.calls[0][0] and "大佛" in critic.seen[0]
    assert BUDDHA in critic.seen[0]  # 審圖看得到玩家寫的那一句（系統提示寫明那是資料）
    assert _tick(game, painter, critic) == [f"#{pid} 佛掌 收了，到齊了等管理者上架"]
    wallet = Wallet(game.world.db)
    assert moves.of(wallet.purchase(pid)).status == orders.REVIEW
    assert _tick(game, painter, critic) == []  # 沒有要畫的了
    row = actions.admin_view(_admin(on, game.world))["moves"]["open"][0]
    assert row["studio"] == {"painted": 2, "failed": ""} and row["have"]
    assert "上架了" in actions.admin_move_release(_admin(on, game.world), pid)[-1]


def test_a_moves_drawing_is_painted_from_an_english_object_description_without_the_sprite(on):
    """2026-11-16 #591「棍」、#592「神弓」畫二、三十次全掛：klein 讀不懂中文的「棍」，附的立繪又被當成要畫的人。
    審圖的先把那一樣寫成英文的物件描述；畫圖時提示詞不留中文、不附立繪；審圖照舊看立繪與玩家那一句。"""
    game = _game(on)
    pid = _move_order(on, game)

    class Words(Critic):
        asked = []

        def describe_object(self, label, text):
            self.asked.append((label, text))
            return "a giant serene golden Buddha statue, palms together"

    painter, critic = Painter(), Words()
    assert _tick(game, painter, critic) == [f"#{pid} 大佛 收了"]
    assert critic.asked == [("大佛", BUDDHA)]
    prompt, refs = painter.calls[0]
    assert "golden Buddha statue" in prompt and "大佛" not in prompt and BUDDHA not in prompt
    assert refs == 0 and "No person" in prompt  # 不附斗笠小子
    assert "大佛" in critic.seen[0] and BUDDHA in critic.seen[0]


def test_a_move_without_a_description_paints_as_before(on):
    game = _game(on)
    pid = _move_order(on, game)
    painter = Painter()
    assert _tick(game, painter, Critic()) == [f"#{pid} 大佛 收了"]
    assert "「大佛」" in painter.calls[0][0] and painter.calls[0][1] == 1


def test_a_failed_review_is_fixed_from_the_last_picture(on):
    game = _game(on)
    pid = _move_order(on, game)
    painter = Painter()
    critic = Critic([studio.Verdict(False, ["佛像多了一隻手"], "Remove the extra arm.")])
    assert _tick(game, painter, critic) == [f"#{pid} 大佛 收了"]
    fix, refs = painter.calls[1]
    assert "Remove the extra arm." in fix and refs == 2  # 上一張＋參考圖
    assert Wallet(game.world.db).purchase(pid).data["studio"]["painted"] == 2


def test_three_misses_stop_until_the_admin_says_again(on):
    game = _game(on)
    pid = _move_order(on, game)
    painter = Painter()
    no = studio.Verdict(False, ["有字"], "Remove the text.")
    lines = _tick(game, painter, Critic([no, no, no]))
    assert len(painter.calls) == studio.MAX_TRIES and "停手等管理者" in lines[0] and "有字" in lines[0]
    assert _tick(game, painter, Critic()) == []  # 停手了不再畫（不燒錢）
    admin = _admin(on, game.world)
    row = actions.admin_view(admin)["moves"]["open"][0]
    assert row["studio"]["painted"] == 3 and "大佛：有字" in row["studio"]["failed"]
    assert "交回畫坊" in actions.admin_studio_retry(admin, pid)[-1]
    assert "沒有停手" in actions.admin_studio_retry(admin, pid)[-1]
    assert _tick(game, painter, Critic()) == [f"#{pid} 大佛 收了"]
    assert actions.admin_studio_retry(game, pid)[-1] == "（此刻無法這麼做。）"  # 不是管理者


def test_a_look_sheet_that_never_passes_is_skipped_and_the_rest_are_painted(on):
    """企劃者 2026-11-04：某一張十次都沒畫好就先跳過、把其他張畫完，全部輪過了才停手等管理者
    （#495 卡在走一趟揮砍，排在後面的打坐、推一直輪不到）。「再畫一次」連跳過的一起清掉。"""
    game = _game(on)
    actions.order(game, "雪衣", "長髮飄飄的仙子", "look-ref-805")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    root = actions.image_root(game)
    folder = orders.folder(root, orders.look_id(pid))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ref.png").write_bytes(b"portrait")

    class NoHit(Critic):
        def review(self, checklist, image, refs):
            self.seen.append(checklist)
            hit = orders.ACTIONS["hero_bare_hit"] in checklist
            return studio.Verdict(False, ["挨打那張讀不出來"], "redo") if hit else studio.Verdict(True)

    painter, critic = Painter(), NoHit()
    lines = []
    for _ in range(len(orders.SHEETS) + 2):
        lines += _tick(game, painter, critic, tries=2)
    assert any("hero_bare_hit 沒畫好，先跳過、畫其他張" in line for line in lines)
    assert "停手等管理者" in lines[-1] and "hero_bare_hit" in lines[-1]
    assert set(orders.SHEETS) - set(orders.present(root, orders.look_id(pid))) == {"hero_bare_hit"}  # 其他十五張都畫了
    data = Wallet(game.world.db).purchase(pid).data["studio"]
    assert list(data["skipped"]) == ["hero_bare_hit"] and "沒畫好的 1 張" in data["failed"]
    assert orders.of(Wallet(game.world.db).purchase(pid)).status == orders.PENDING  # 十六張沒齊，不會待審
    assert _tick(game, painter, critic) == []  # 停手了不再畫
    assert studio.retry(Wallet(game.world.db), pid)
    assert "skipped" not in Wallet(game.world.db).purchase(pid).data["studio"]
    assert _tick(game, painter, Critic())[0].startswith(f"#{pid} hero_bare_hit 收了")


def test_a_cut_that_fails_counts_as_a_miss(on):
    game = _game(on)
    pid = _move_order(on, game)
    tries = []

    def bad_cut(job, raw):
        tries.append(1)
        if len(tries) == 1:
            raise studio.CutError("去背之後什麼都不剩")
        return ART

    painter = Painter()
    assert studio.tick(game.content, game.world, actions.image_root(game), actions.WEB_IMG, painter, Critic(), bad_cut) == [f"#{pid} 大佛 收了"]
    assert "pure white background" in painter.calls[1][0]


def test_blocked_and_busy(on):
    game = _game(on)
    pid = _move_order(on, game)

    class Blocked(Painter):
        def paint(self, *a):
            raise studio.PaintBlocked("IMAGE_SAFETY")

    class Busy(Painter):
        def paint(self, *a):
            raise studio.PaintBusy("HTTP 503")

    assert "下一輪再來" in _tick(game, Busy(), Critic())[0]
    assert "studio" not in Wallet(game.world.db).purchase(pid).data  # 忙不算
    assert "生圖的拒畫（IMAGE_SAFETY）" in _tick(game, Blocked(), Critic())[0]


def test_a_rejected_order_is_not_drawn_into(on, monkeypatch):
    game = _game(on)
    pid = _move_order(on, game)
    admin = _admin(on, game.world)

    class Rejecting(Painter):
        def paint(self, *a):  # 畫的時候管理者退回了
            if not self.calls:
                actions.admin_move_reject(admin, pid, "不收")
            return super().paint(*a)

    assert "已經不在等圖" in _tick(game, Rejecting(), Critic())[0]
    assert orders.sheet_file(actions.image_root(game), moves.move_id(pid), "art1") is None


def test_a_wrong_size_from_the_cut_is_refused(on):
    game = _game(on)
    pid = _move_order(on, game)
    big = SHEET["hero_atk_slash"][:30]  # 不是圖
    lines = studio.tick(game.content, game.world, actions.image_root(game), actions.WEB_IMG, Painter(), Critic(), lambda j, r: big)
    assert "格式不對" in lines[0] and Wallet(game.world.db).purchase(pid).data["studio"]["failed"]


def test_a_look_starts_from_its_portrait_and_draws_ten_sheets(on):
    game = _game(on)
    actions.order(game, "雪衣", "長髮飄飄，仙氣十足的仙子", "look-ref-001")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    painter, critic = Painter(), Critic()
    PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20

    class PortraitPainter(Painter):
        def paint(self, prompt, images, aspect, size):
            super().paint(prompt, images, aspect, size)
            return PNG

    painter = PortraitPainter()
    assert _tick(game, painter, critic) == [f"#{pid} 定裝照好了"]
    assert "長髮飄飄" in painter.calls[0][0] and "定裝照" in painter.calls[0][0]
    root = actions.image_root(game)
    assert (orders.folder(root, orders.look_id(pid)) / "ref.png").read_bytes() == PNG
    lines = []
    for _ in orders.SHEETS:
        lines += _tick(game, painter, critic)
    assert lines[-1].endswith("到齊了等管理者上架") and len(lines) == len(orders.SHEETS)
    assert all(refs == 2 for _, refs in painter.calls[1:])  # 每一張都附斗笠那一張＋定裝照
    assert "same face, hair, clothes" in painter.calls[1][0]
    assert orders.of(Wallet(game.world.db).purchase(pid)).status == orders.REVIEW
    row = actions.admin_view(_admin(on, game.world))["open"][0]
    assert row["studio"]["painted"] == 1 + len(orders.SHEETS)


def test_the_players_words_are_painted_as_an_english_description(on):
    """2026-11-04 畫坊量測：玩家那一句中文原封不動塞進提示詞，「女版斗笠小子」十次都畫成參考圖的男孩；換成英文描述第一次就過。
    定裝照照那一句寫；十六張照定裝照寫（畫的是定裝照上那個人），一套只問一次、記在訂單上；審圖的照舊看玩家那一句。"""
    game = _game(on)
    actions.order(game, "雪衣", "女版斗笠小子", "look-ref-804")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    PNG = b"\x89PNG\r\n\x1a\n" + b"1" * 20

    class PortraitPainter(Painter):
        def paint(self, prompt, images, aspect, size):
            super().paint(prompt, images, aspect, size)
            return PNG

    class Words(Critic):
        texts, images = [], []

        def describe_text(self, text):
            self.texts.append(text)
            return "a girl with two long braids under a conical straw hat"

        def describe_image(self, image):
            self.images.append(image)
            return "a girl in a tan plaid vest and a grey scarf"

    painter, critic = PortraitPainter(), Words()
    assert _tick(game, painter, critic) == [f"#{pid} 定裝照好了"]
    assert critic.texts == ["女版斗笠小子"]
    assert "two long braids" in painter.calls[0][0] and "女版斗笠小子" not in painter.calls[0][0]
    assert "女版斗笠小子" in critic.seen[0]  # 審圖照舊對玩家那一句
    _tick(game, painter, critic)
    _tick(game, painter, critic)
    assert critic.images == [PNG]  # 兩張只描述一次（記在訂單上，照定裝照的指紋）
    assert all("tan plaid vest" in p and "女版斗笠小子" not in p for p, _ in painter.calls[1:3])
    studio_data = Wallet(game.world.db).purchase(pid).data["studio"]
    assert studio_data["design"]["text"] == "a girl in a tan plaid vest and a grey scarf"
    # 審圖的沒有這兩個本事（測試假人）就照舊用玩家那一句：上一條測試就是這樣


def test_dodge_and_fall_are_painted_from_a_gray_silhouette_but_reviewed_against_the_hat_boy(on):
    """閃避、被擊倒兩張畫圖時第一張參考圖換成灰色剪影（studio.POSE；2026-11-03 量：彩色原圖會被當成要畫的人，
    斗笠、格紋護甲漏到玩家的角色身上，第一次就過的比例 dodge 6%→31%、fall 6%→17%）。審圖照舊看彩色原圖，其他張照舊。"""
    game = _game(on)
    actions.order(game, "雪衣", "長髮飄飄，仙氣十足的仙子", "look-ref-002")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    folder = orders.folder(actions.image_root(game), orders.look_id(pid))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ref.png").write_bytes(b"portrait")
    jobs = {j.slot: j for j in studio.jobs(game.content, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG)
            if j.pid == pid}
    assert set(jobs) == {"hero_bare_idle"}  # 一張單一次只排下一張：先確認其他張不帶剪影
    assert jobs["hero_bare_idle"].pose is None and studio.SHEET_EXTRA in jobs["hero_bare_idle"].prompt
    for sheet in orders.SHEETS:  # 讓 dodge 變成下一張
        if sheet == "hero_bare_dodge":
            break
        orders.save_sheet(actions.image_root(game), orders.look_id(pid), sheet, SHEET[sheet])
    job = next(j for j in studio.jobs(game.content, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG)
               if j.pid == pid)
    assert job.slot == "hero_bare_dodge" and job.pose == studio.POSE_DIR / "hero_bare_dodge.png"
    assert studio.POSE_EXTRA in job.prompt and studio.SHEET_EXTRA not in job.prompt

    class Seen(Painter):
        def paint(self, prompt, images, aspect, size):
            self.images = images
            return super().paint(prompt, images, aspect, size)

    class SeenCritic(Critic):
        def review(self, checklist, image, refs):
            self.refs = refs
            return super().review(checklist, image, refs)

    painter, critic = Seen(), SeenCritic()
    assert studio.work(job, painter, critic, cut).ok
    assert painter.images[0] == job.pose.read_bytes() and painter.images[1] == b"portrait"
    assert critic.refs[0] == SHEET["hero_bare_dodge"]  # 審圖照舊看斗笠小子的彩色原圖
    for sheet in studio.POSE:  # 剪影要跟著程式一起進版控（scripts/make_pose_refs.py 產的）
        assert (studio.POSE_DIR / f"{sheet}.png").is_file(), sheet


def test_the_run_silhouette_drops_the_hat_boys_sword():
    """跑步的剪影去掉斗笠小子腰間的劍（2026-11-04 #495：留著劍的剪影六張都被判「帶兵器」）：細長的拿掉，身體一點不少。"""
    pytest.importorskip("scipy")  # make_pose_refs 要 scipy（畫坊程式才裝；跟下面真的切圖那幾條同一個規矩）
    import importlib.util
    from pathlib import Path

    import numpy as np

    path = Path(__file__).resolve().parents[4] / "scripts" / "make_pose_refs.py"
    spec = importlib.util.spec_from_file_location("make_pose_refs", path)
    pose = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pose)
    assert "hero_run" in studio.POSE and "hero_run" in pose.NO_PROPS
    cell = np.zeros((220, 220), dtype=bool)
    cell[60:200, 80:140] = True  # 身體
    cell[150:155, 20:80] = True  # 劍：五列粗、往後伸出去
    out = pose.no_props(cell)
    assert out[60:200, 80:140].all() and not out[150:155, 20:70].any()  # 貼著身體的那幾點會留著，不要緊


def test_budget_and_fake_orders_are_skipped(on, monkeypatch):
    game = _game(on)
    _move_order(on, game)
    assert _tick(game, Painter(), Critic(), budget=0) == []
    monkeypatch.setenv(actions.GEN_ENV, "fake")  # 假的生圖器當場抄好了：畫坊不碰
    other = _game(on, "楚留香")
    actions.order(other, "雪衣", "長髮飄飄", "look-ref-002")
    jobs = studio.jobs(on, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG)
    assert [j.kind for j in jobs] == ["move"]


# ── 真的切圖（要 Pillow、numpy、scipy：畫坊程式才裝） ──


def test_the_real_cut_keeps_one_subject_and_cuts_a_sheet():
    pytest.importorskip("scipy")
    import io

    from PIL import Image

    from tianxia.features.looks import cutting

    im = Image.new("RGB", (1024, 1024), "white")
    for x in range(300, 700):
        for y in range(200, 800):
            im.putpixel((x, y), (180, 120, 40))
    im.putpixel((10, 10), (0, 0, 0))  # 雜點
    raw = io.BytesIO()
    im.save(raw, "PNG")
    out = Image.open(io.BytesIO(cutting.art_bytes(raw.getvalue())))
    assert out.mode == "RGBA" and out.size == (400, 600)
    # 法相只挖「單獨佔主體 ART_HOLE_SHARE% 以上」的那一塊（2026-11-03 量 12 張真實輸出定的；
    # 無條件挖會把菊花的花瓣之間挖穿〔實測挖掉 23%〕，不挖則盤龍圍住的背景留著、審圖十次全擋）。
    def _art(pale_box):
        im = Image.new("RGB", (1024, 1024), "white")
        for x in range(300, 700):
            for y in range(200, 800):
                im.putpixel((x, y), (180, 120, 40))
        x0, y0, x1, y1 = pale_box
        for x in range(x0, x1):
            for y in range(y0, y1):
                im.putpixel((x, y), (255, 255, 255))
        b = io.BytesIO()
        im.save(b, "PNG")
        return Image.open(io.BytesIO(cutting.art_bytes(b.getvalue())))

    big = _art((400, 350, 600, 650))  # 圍出來的一大塊背景（佔主體三成，同盤龍）
    assert big.getpixel((200, 300))[3] == 0, "圍出來的那一大塊背景要挖掉"
    assert big.getpixel((20, 300))[3] > 0, "主體本身不能被挖掉"
    small = _art((450, 450, 510, 510))  # 主體內部的小塊淺色（花瓣之間、指縫，佔主體 1.5%）
    assert small.getpixel((180, 180))[3] > 0, "主體內部的小塊淺色不准被挖成破洞"
    with pytest.raises(studio.CutError):
        blank = io.BytesIO()
        Image.new("RGB", (512, 512), "white").save(blank, "PNG")
        cutting.art_bytes(blank.getvalue())
    flat = Image.open(io.BytesIO(SHEET["hero_atk_slash"])).convert("RGBA")
    white = Image.new("RGBA", flat.size, "white")
    white.alpha_composite(flat)
    src = Image.new("RGB", (660, 440), "white")  # 斗笠小子那六格排成 3×2 再切回來
    for k in range(6):
        src.paste(white.crop((k * 220, 0, k * 220 + 220, 220)).convert("RGB"), ((k % 3) * 220, (k // 3) * 220))
    buf = io.BytesIO()
    src.save(buf, "PNG")
    strip = cutting.sheet_bytes(buf.getvalue(), "hero_atk_slash")
    assert orders.sheet_problem("hero_atk_slash", strip) is None


def test_we_catch_the_bad_cuts_ourselves_before_paying_for_a_review():
    """切完自己先驗一遍（cutting.sheet_problems；Joy 2026-11-02「把能過的方法模組化」）：空格、腳下的地面線、
    貼到上緣這幾樣機器看得出來，就不要花一次審圖的錢——丟 CutProblem，畫坊照它帶的那一句英文重畫。
    每一條都是實際踩過的（#3 hero_atk_slash：「第2格是空的，只有一條地面線」「各格腳下畫有多餘的地面橫線」）。"""
    pytest.importorskip("scipy")
    import io

    from PIL import Image

    from tianxia.features.looks import cutting

    def strip_of(cells):
        im = Image.new("RGBA", (len(cells) * cutting.CELL, cutting.CELL), (0, 0, 0, 0))
        for k, draw in enumerate(cells):
            draw(im, k * cutting.CELL)
        return im

    def person(im, ox, top=60, bottom=cutting.BY, arm=None):
        for y in range(top, bottom):
            for x in range(ox + 80, ox + 140):
                im.putpixel((x, y), (40, 40, 60, 255))
        if arm is not None:  # 手伸到不同高度：每一格的形狀才不一樣（切格會把左右置中）
            for y in range(arm, arm + 10):
                for x in range(ox + 140, ox + 190):
                    im.putpixel((x, y), (40, 40, 60, 255))

    def ground(im, ox):
        for x in range(ox + 4, ox + cutting.CELL - 4):
            for y in range(cutting.BY - 2, cutting.BY):
                im.putpixel((x, y), (60, 60, 60, 255))

    good = strip_of([lambda im, ox, a=a: person(im, ox, arm=a) for a in (80, 120, 160)])
    assert cutting.sheet_problems(good, 3) == ([], "")

    empty = strip_of([lambda im, ox: person(im, ox), lambda im, ox: None, lambda im, ox: person(im, ox)])
    bad, fix = cutting.sheet_problems(empty, 3)
    assert any("第 2 格幾乎是空的" in b for b in bad) and "frame 2 is empty" in fix

    lined = strip_of([lambda im, ox: (person(im, ox), ground(im, ox))] * 3)
    bad, fix = cutting.sheet_problems(lined, 3)
    assert any("橫跨整格的線" in b for b in bad) and "do NOT draw any ground line" in fix

    high = strip_of([lambda im, ox: person(im, ox, top=0)] * 3)
    bad, fix = cutting.sheet_problems(high, 3)
    assert any("貼到上緣" in b for b in bad) and "empty space above the head" in fix

    # 壞的那一條走的是 CutProblem（畫坊照它帶的那一句重畫，不叫審圖）。照實際踩到的樣子造：
    # 第二格沒有人、只有一條地面線（#3 hero_atk_slash「第2格是空的，只有一條地面線」）
    buf = io.BytesIO()
    src = Image.new("RGB", (3 * 260, 400), "white")
    for k in range(3):
        ox = k * 260
        if k == 1:
            for x in range(ox + 20, ox + 240):  # 只有線
                for y in range(352, 356):
                    src.putpixel((x, y), (60, 60, 60))
            continue
        for y in range(60, 356):
            for x in range(ox + 110, ox + 150):
                src.putpixel((x, y), (40, 40, 60))
    src.save(buf, "PNG")
    with pytest.raises(studio.CutProblem) as caught:
        cutting.sheet_bytes(buf.getvalue(), "hero_bare_hit")
    assert caught.value.fix, "要帶一句給生圖的改法"


def test_cut_sheets_come_out_the_same_height_as_the_hat_boy_so_weapons_line_up():
    """web/arena_anim.js 的 RING_HAND（每一格的手部座標）是照預設斗笠小子 155 高的身體寫死的，
    所以切出來的自建形象一定要跟它一樣高，兵器才掛得準（Joy 2026-11-02「兵器套用上去就破圖了」）。
    照斗笠寬縮放做不到這件事：沒戴斗笠量到的是頭髮，連預設的 hero_bare_idle 重切都算成 199 高。"""
    pytest.importorskip("scipy")
    import io

    import numpy as np
    from PIL import Image

    from tianxia.features.looks import cutting

    def heights(data, frames):
        a = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))[..., 3]
        out = []
        for k in range(frames):
            ys = np.nonzero((a[:, k * cutting.CELL:(k + 1) * cutting.CELL] > 32).max(1))[0]
            out.append(int(ys.max() - ys.min() + 1) if len(ys) else 0)
        return out

    # 預設的斗笠小子重切一次：身高要跟原圖一樣（新規則不能改掉既有的圖）
    for name in ("hero_bare_idle", "hero_atk_slash"):
        cols, rows = cutting.LAYOUT[name]
        flat = Image.open(actions.WEB_IMG / "arena" / f"{name}.webp").convert("RGBA")
        white = Image.new("RGBA", flat.size, "white")
        white.alpha_composite(flat)
        src = Image.new("RGB", (cols * cutting.CELL, rows * cutting.CELL), "white")
        for k in range(cols * rows):
            src.paste(white.crop((k * cutting.CELL, 0, (k + 1) * cutting.CELL, cutting.CELL)).convert("RGB"),
                      ((k % cols) * cutting.CELL, (k // cols) * cutting.CELL))
        buf = io.BytesIO()
        src.save(buf, "PNG")
        after = heights(cutting.sheet_bytes(buf.getvalue(), name), cols * rows)
        assert max(after) == pytest.approx(cutting.BODY[name], abs=2), (name, after)

    # 一個「高瘦、沒斗笠」的人：也要被縮到標準身高，不是塞滿格子
    src = Image.new("RGB", (4 * 260, 400), "white")
    for k in range(4):
        ox = k * 260 + 130
        for y in range(30, 370):  # 身子：高瘦、沒有斗笠
            for x in range(ox - 22, ox + 22):
                src.putpixel((x, y), (40, 40, 60))
        arm = 80 + k * 60  # 手伸到不同高度：切格會把每一格水平置中，所以要改形狀才看得出動作
        reach = 86 + (40 if k == 2 else 0)  # 第 3 格往前探（新的前後擺幅那一關）
        for y in range(arm, arm + 16):
            for x in range(ox + 22, ox + reach):
                src.putpixel((x, y), (40, 40, 60))
    buf = io.BytesIO()
    src.save(buf, "PNG")
    strip = cutting.sheet_bytes(buf.getvalue(), "hero_bare_idle")
    tall = heights(strip, 4)
    assert max(tall) == pytest.approx(cutting.BODY["hero_bare_idle"], abs=2), tall
    # 而且不准被切到：頭離上緣要有空白、腳不超過地平線（以前照斗笠寬縮放時，沒斗笠的頭會被上緣裁掉）
    a = np.asarray(Image.open(io.BytesIO(strip)).convert("RGBA"))[..., 3]
    assert a[0].max() == 0, "最上面那一列有東西：頭被切到格子邊界了"
    for k in range(4):
        rows = np.nonzero((a[:, k * cutting.CELL:(k + 1) * cutting.CELL] > 32).max(1))[0]
        assert rows.min() >= 2 and rows.max() <= cutting.BY + 2, (k, rows.min(), rows.max())


def test_frames_that_barely_move_are_sent_back_to_be_redrawn():
    """動作幅度太小＝看起來不會動（Joy 2026-11-02「原版斗笠小子會一直前後晃動，新模型不會」）。
    規則是「不准比斗笠小子更懶」：每一張照參考圖量出來的重疊率上限（cutting.MOVE_MAX）。
    不能用單一門檻——hero_bare_fall 的第 5、6 格是躺著不動，本來就幾乎一樣。"""
    pytest.importorskip("scipy")
    import io

    from PIL import Image

    from tianxia.features.looks import cutting, orders

    # 預設的斗笠小子一張都不該被判（這張表就是照它量的）
    for sheet, frames in orders.SHEETS.items():
        im = Image.open(orders.reference(actions.WEB_IMG, sheet))
        bad, _ = cutting.sheet_problems(im, frames, sheet)
        assert not bad, (sheet, bad)

    def strip(shift, frames=4):
        """每一格往右挪 shift 像素（shift 小＝幾乎沒動）；第 3 格另外往前探，免得先被「前後擺幅」那一關擋掉。
        前探 15 不是 45：45 會讓第 3 格伸進第 4 格，被「一格只能有一塊」擋下（真的切出來的格不會跨格）。"""
        im = Image.new("RGBA", (frames * cutting.CELL, cutting.CELL), (0, 0, 0, 0))
        for k in range(frames):
            ox = k * cutting.CELL + 70 + k * shift + (15 if k == 2 else 0)
            for y in range(cutting.BY - 150, cutting.BY):
                for x in range(ox, ox + 60):
                    im.putpixel((x, y), (40, 40, 60, 255))
        return im

    bad, fix = cutting.sheet_problems(strip(1), 4, "hero_bare_idle")
    assert any("動作幅度太小" in b for b in bad) and "clearly different pose" in fix
    assert cutting.sheet_problems(strip(30), 4, "hero_bare_idle")[0] == [], "動得夠多的不該被判"
    # 躺著不動那一張不驗（不然收場那兩格永遠過不了）
    assert cutting.sheet_problems(strip(1, 6), 6, "hero_bare_fall")[0] == []
    # 沒給張名就不驗這一項（舊呼叫端）
    assert cutting.sheet_problems(strip(1), 4)[0] == []


def test_two_row_sheets_are_cut_in_the_gap_not_at_the_midline():
    """3×2 的圖第一排畫得比半張高（腳伸過中線）：切線要落在兩排之間的空白，不是等分線
    （2026-11-03 畫坊量測：#495 hero_bare_fall 十次全掛，審圖寫「上方出現多餘的另一雙腳」——是我們切壞的）。
    等分線本來就在空白裡的圖，切線不變。"""
    pytest.importorskip("scipy")
    import numpy as np

    from tianxia.features.looks import cutting

    tall = np.zeros((400, 300), dtype=bool)
    tall[20:230, 100:160] = True  # 第一排的人，腳在 230（中線 200）
    tall[270:390, 100:160] = True  # 第二排
    assert cutting.row_cuts(tall, 2) == [0, 230, 400]  # 空白裡離中線最近的那一列
    fits = np.zeros((400, 300), dtype=bool)
    fits[20:180, 100:160] = True
    fits[230:390, 100:160] = True
    assert cutting.row_cuts(fits, 2) == [0, 200, 400]  # 原本就切在空白裡：照舊


def test_a_frame_with_a_second_figure_or_a_stray_fragment_is_sent_back():
    """一格只能有一塊、而且不能只剩一小塊（2026-11-03 量：斗笠小子與過關的那幾套一百多格全部一塊、最少是其他格的 0.68；
    被審圖擋下的多一個人、別格的腳是 2～4 塊，只剩一雙腳的那一格是 0.13）。機械驗就擋，不花審圖的錢。"""
    pytest.importorskip("scipy")
    from PIL import Image

    from tianxia.features.looks import cutting

    def strip(extra=None, small=None):
        im = Image.new("RGBA", (4 * cutting.CELL, cutting.CELL), (0, 0, 0, 0))
        for k in range(4):
            top = cutting.BY - (20 if k == small else 150)
            for y in range(top, cutting.BY):
                for x in range(k * cutting.CELL + 60 + 15 * k, k * cutting.CELL + 120 + 15 * k):
                    im.putpixel((x, y), (40, 40, 60, 255))
        if extra is not None:  # 那一格上方多一塊（別格的腳）
            for y in range(10, 40):
                for x in range(extra * cutting.CELL + 150, extra * cutting.CELL + 180):
                    im.putpixel((x, y), (40, 40, 60, 255))
        return im

    assert cutting.sheet_problems(strip(), 4)[0] == []
    bad, fix = cutting.sheet_problems(strip(extra=2), 4)
    assert bad == ["第 3 格不只一塊（多一個人，或別格的手腳碎片）"] and "exactly ONE character" in fix
    bad, _ = cutting.sheet_problems(strip(small=1), 4)
    assert len(bad) == 1 and bad[0].startswith("第 2 格只剩一小塊")


def test_a_sprite_that_never_moves_forward_is_sent_back():
    """側面視角的「前後晃動」是水平的：量過斗笠小子的待機——最前端擺 19 px、垂直只有 3 px，重疊率卻有 0.845。
    所以光看重疊率擋不住「原地微動」（第一版重畫出來重疊 0.93 過關，實機看起來還是不動，Joy 2026-11-02
    「斗笠小子有在前後移動，但是我們新的模型不會…最嚴重的就是他往前的那一下」）。cutting.SWAY_MIN 補這一關。"""
    pytest.importorskip("scipy")
    import io

    from PIL import Image

    from tianxia.features.looks import cutting, orders

    for sheet, frames in orders.SHEETS.items():  # 預設的斗笠小子一張都不該被判（門檻就是照它的三分之一訂的）
        bad, _ = cutting.sheet_problems(Image.open(orders.reference(actions.WEB_IMG, sheet)), frames, sheet)
        assert not bad, (sheet, bad)

    def strip(front_shift):
        """四格：第 3 格整個往前 front_shift 像素（其餘同一個姿勢，但手的高度各不同，免得先被「動作幅度」那一關擋掉）。"""
        im = Image.new("RGBA", (4 * cutting.CELL, cutting.CELL), (0, 0, 0, 0))
        for k in range(4):
            ox = k * cutting.CELL + 60 + (front_shift if k == 2 else 0)
            for y in range(cutting.BY - 150, cutting.BY):
                for x in range(ox, ox + 50):
                    im.putpixel((x, y), (40, 40, 60, 255))
            arm = cutting.BY - 120 + k * 12
            for y in range(arm, arm + 10):
                for x in range(ox + 50, ox + 110):
                    im.putpixel((x, y), (40, 40, 60, 255))
        return im

    bad, fix = cutting.sheet_problems(strip(2), 4, "hero_bare_idle")
    assert any("前後移動" in b for b in bad) and "forward and back" in fix
    assert cutting.sheet_problems(strip(40), 4, "hero_bare_idle")[0] == [], "往前探夠多的不該被判"


def test_the_idle_prompt_asks_for_the_forward_bob_not_a_vertical_breath():
    """待機那一張要的是往前探（水平），不是上下呼吸——寫成「直上直下、不准前傾」那一版實機完全不動。"""
    from tianxia.features.looks import orders

    order = orders.Order(pid=1, owner="甲", name="試", prompt="紅衣少女", status=orders.PENDING,
                         reason="", look="u1", time=0.0)
    idle = orders.gen_prompts(order)["hero_bare_idle"]
    assert "steps FORWARD" in idle and "frame 3" in idle
    assert "do NOT lean forward" not in idle


def test_idle_can_be_built_from_a_stance_frame_and_passes_our_own_checks():
    """待機用合成的（Joy 2026-11-02 選的）：拿一張過關的站姿，第 3 格整個往前 19 px 再收回——
    正是量斗笠小子量到的動作（前端擺 19 px、垂直 3 px）。合出來的要過得了我們自己那幾關。"""
    pytest.importorskip("scipy")
    import io

    import numpy as np
    from PIL import Image

    from tianxia.features.looks import cutting, orders

    src = (actions.WEB_IMG / "arena" / "hero_atk_slash.webp").read_bytes()
    idle = cutting.idle_from_stance(src, frame=0)
    assert orders.sheet_problem("hero_bare_idle", idle) is None
    assert cutting.sheet_problems(Image.open(io.BytesIO(idle)), 4, "hero_bare_idle")[0] == []
    a = np.asarray(Image.open(io.BytesIO(idle)).convert("RGBA"))[..., 3] > 32
    fronts, feet = [], []
    for k in range(4):
        c = a[:, k * cutting.CELL:(k + 1) * cutting.CELL]
        ys, xs = np.nonzero(c)
        fronts.append(int(xs.max()))
        feet.append(int(ys.max()))
    assert max(fronts) - min(fronts) == max(cutting.IDLE_STEPS), fronts  # 往前探的幅度
    assert fronts[2] == max(fronts), "第 3 格要在最前面"
    assert len(set(feet)) == 1, "腳底要還在同一條地平線上"


def test_refit_rescales_an_old_oversized_sheet_without_redrawing_it():
    """2026-11-02 之前切的自建形象高 190～200（照斗笠寬），生圖的原圖沒留著：refit 直接把成品縮回標準身高。"""
    pytest.importorskip("scipy")
    import io

    import numpy as np
    from PIL import Image

    from tianxia.features.looks import cutting

    big = Image.new("RGBA", (4 * cutting.CELL, cutting.CELL), (0, 0, 0, 0))
    for k in range(4):
        for y in range(cutting.BY - 200, cutting.BY):
            for x in range(k * cutting.CELL + 80, k * cutting.CELL + 130):
                big.putpixel((x, y), (40, 40, 60, 255))
    buf = io.BytesIO()
    big.save(buf, "WEBP")
    fixed = cutting.refit(buf.getvalue(), "hero_bare_idle")
    a = np.asarray(Image.open(io.BytesIO(fixed)).convert("RGBA"))[..., 3]
    for k in range(4):
        ys = np.nonzero((a[:, k * cutting.CELL:(k + 1) * cutting.CELL] > 32).max(1))[0]
        assert int(ys.max() - ys.min() + 1) == pytest.approx(cutting.BODY["hero_bare_idle"], abs=2)
        assert ys.max() == pytest.approx(cutting.BY, abs=2), "腳底要還在地平線上"
    assert cutting.refit(fixed, "hero_bare_idle") == fixed, "已經對的那一條原樣回傳"


def test_the_sheet_checklist_judges_the_action_as_a_whole_not_frame_by_frame():
    """Joy 2026-11-02 定的標準：出招那四張不要求逐格對準手的位置（六格動作圖生圖做不到，#3 一直卡在
    「第2格雙拳未併攏舉至右肩上方」這種理由），但硬規則全留。寬袖、飄帶也不算「手上拿著東西」。

    企劃者 2026-11-03 再放寬（#28、#29 的 hero_bare_idle 各十次全掛在「第3格前傾不明顯」「第4格出現跨步」
    「與參考圖的動作順序不符」）：{action} 那段是給生圖的 brief，不是給審圖的逐格清單，所以不算過不了的
    項目要逐條點名——哪一格是極點、傾多遠、手腳位置、格的順序。硬規則照舊全留。"""
    check = studio.CHECK_SHEET
    assert "the strip as a whole reads as that kind of action" in check
    assert "NOT a per-frame checklist for you" in check
    for not_a_criterion in ("which frame carries the extreme of the motion", "how far a frame leans, steps or "
                            "shifts", "exact limb and hand positions", "the frame order are NOT pass criteria"):
        assert not_a_criterion in check, not_a_criterion
    # 唯一還擋得下來的動作理由：整串讀起來是別的動作、或每一格都一樣
    assert "reads as a different action altogether" in check and "the frames are all identical" in check
    assert "loose sleeves, ribbons, sashes and long hair are not objects" in studio.GEAR_NONE and "{gear}" in check
    # 去背留下的 1～2 px 白邊不算雜物（量過：佔實心像素 0.0～0.2%，斗笠小子的原圖也一樣）
    assert "ignore single-pixel fringes" in check and "the default " in check
    check = check.format(frames=4, action="idle", gear=studio.GEAR_NONE)
    for hard in ("exactly 4 frames", "one whole character in each", "same character as reference 2",
                 "holds no weapon or object", "side view facing right", "feet roughly on the same ground line"):
        assert hard in check, hard


def test_the_sheet_prompt_forbids_a_drawn_ground_line():
    """提示詞原本只說 no ground shadow（不要陰影），生圖照樣畫地平線，去背留著它、切格被帶歪。"""
    order = orders.Order(pid=1, owner="甲", name="試", prompt="紅衣少女", status=orders.PENDING,
                         reason="", look="u1", time=0.0)
    for prompt in orders.gen_prompts(order).values():
        assert "NO ground line" in prompt and "no horizon line" in prompt


# ── 真的去叫的那兩家（假的連線：看送出去的長什麼樣、回來的怎麼讀） ──


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


class _Session:
    def __init__(self, resp):
        self.resp, self.sent = resp, []

    def post(self, url, headers, json, timeout):
        self.sent.append((url, headers, json))
        return self.resp


def test_the_painter_sends_prompt_and_pictures_and_reads_the_last_image():
    pytest.importorskip("PIL")
    import base64

    from tianxia.features.looks.studio_api import GeminiPainter

    img = base64.b64encode(b"png!").decode()
    ok = _Resp(200, {"candidates": [{"content": {"parts": [{"text": "draft"}, {"inlineData": {"data": base64.b64encode(b"a").decode()}},
                                                         {"inlineData": {"mimeType": "image/png", "data": img}}]}}]})
    session = _Session(ok)
    painter = GeminiPainter(key="k", model="gemini-3.1-flash-image", session=session)
    assert painter.paint("畫一尊大佛", [ART], "1:1", "1K") == b"png!"
    url, headers, body = session.sent[0]
    assert url.endswith("/gemini-3.1-flash-image:generateContent") and headers == {"x-goog-api-key": "k"}
    parts = body["contents"][0]["parts"]
    assert parts[0] == {"text": "畫一尊大佛"} and parts[1]["inlineData"]["mimeType"] == "image/png"
    assert body["generationConfig"] == {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1", "imageSize": "1K"}}
    with pytest.raises(studio.PaintBusy):
        GeminiPainter(key="k", session=_Session(_Resp(503, {}))).paint("x", [], "1:1", "1K")
    with pytest.raises(studio.PaintBlocked, match="SAFETY"):
        GeminiPainter(key="k", session=_Session(_Resp(200, {"promptFeedback": {"blockReason": "SAFETY"}}))).paint("x", [], "1:1", "1K")
    with pytest.raises(studio.PaintBlocked, match="IMAGE_SAFETY"):
        GeminiPainter(key="k", session=_Session(_Resp(200, {"candidates": [{"finishReason": "IMAGE_SAFETY"}]}))).paint("x", [], "1:1", "1K")


def test_the_critic_asks_for_a_verdict_and_reads_it():
    pytest.importorskip("PIL")
    from types import SimpleNamespace as NS

    from tianxia.features.looks.studio_api import CRITIC_MODEL, ClaudeCritic

    class Messages:
        def __init__(self, replies):
            self.replies, self.sent = list(replies), []

        def create(self, **kw):
            self.sent.append(kw)
            return self.replies.pop(0)

    text = lambda t, stop="end_turn": NS(stop_reason=stop, content=[NS(type="text", text=t)])  # noqa: E731
    msgs = Messages([text('{"pass": false, "problems": ["有字"], "fix": "Remove the text."}'), text('{"pass": true, "problems": [], "fix": ""}'),
                     NS(stop_reason="refusal", content=[]), text("not json")])
    critic = ClaudeCritic(client=NS(beta=NS(messages=msgs)))
    assert critic.review("checklist", ART, [ART]) == studio.Verdict(False, ["有字"], "Remove the text.")
    sent = msgs.sent[0]
    assert sent["model"] == CRITIC_MODEL and sent["extra_body"]["fallbacks"] == "default"
    assert sent["extra_body"]["output_config"]["format"]["type"] == "json_schema"
    content = sent["messages"][0]["content"]
    assert [c["type"] for c in content] == ["text", "image", "text", "text", "image"] and "player" in sent["system"]
    # FB-8002：清單排在要審的圖前面、斷點下在清單上——同一張重畫時說明、參考圖、清單從快取讀，只有要審的那一張是新的
    marked = [i for i, c in enumerate(content) if "cache_control" in c]
    assert marked == [2] and content[2]["text"].startswith("Checklist:") and content[-1]["type"] == "image"
    assert critic.review("c", ART, []).ok
    assert not critic.review("c", ART, []).ok
    assert critic.review("c", ART, []).problems == ["審圖的回答看不懂"]


def test_a_made_look_gets_the_outing_sheets_backfilled(on):
    """形象早就做好上架了（只有擂台那十張），走一趟那六張畫坊補畫（Joy 11/1「探索那邊應該要一起換吧」）：
    定裝照沒了就拿擂台那張站姿當參考，畫的時候附走一趟的斗笠小子（帶劍）那一張，收下之後還是上架的那一套。"""
    game = _game(on)
    actions.order(game, "雪衣", "長髮飄飄的仙子", "look-ref-009")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    admin = _admin(on, game.world)
    for sheet in orders.SHEETS:
        actions.admin_upload(admin, pid, sheet, SHEET[sheet])
    assert "上架了" in actions.admin_release(admin, pid)[-1]
    folder = orders.folder(actions.image_root(game), orders.look_id(pid))
    for sheet in orders.OUTING:
        (folder / f"{sheet}.webp").unlink()
    painter, critic = Painter(), Critic()
    lines = []
    for _ in orders.OUTING:
        lines += _tick(game, painter, critic)
    assert len(lines) == len(orders.OUTING) and _tick(game, painter, critic) == []
    assert all(refs == 2 for _, refs in painter.calls)
    assert all(studio.GEAR_NONE in seen for seen in critic.seen)  # 補畫的走一趟也空手（企劃者 2026-11-03）
    assert "do NOT copy it" in painter.calls[0][0]  # 參考圖那把劍不要抄
    assert orders.of(Wallet(game.world.db).purchase(pid)).status == orders.MADE
    assert len(orders.present(actions.image_root(game), orders.look_id(pid))) == len(orders.SHEETS)


def test_a_move_withdrawn_while_painting_is_not_drawn_into(on):
    """畫坊三張都不過停手了（卡住），或正在畫的時候，下單的人自己撤回：元寶全退、畫回來的那一張不收（Joy 11/2）。"""
    game = _game(on)
    pid = _move_order(on, game)

    class Withdrawing(Painter):
        def paint(self, *a):
            if not self.calls:
                assert "撤回了" in actions.withdraw(game, pid, "move")[-1]
            return super().paint(*a)

    assert "已經不在等圖" in _tick(game, Withdrawing(), Critic())[0]
    assert orders.sheet_file(actions.image_root(game), moves.move_id(pid), "art1") is None
    assert Wallet(game.world.db).purchase(pid).data["reason"] == orders.WITHDRAWN
    assert _tick(game, Painter(), Critic()) == []


# ── 本機生圖（studio_local.LocalPainter；主機的 ComfyUI 跑 FLUX.2 klein）─────────


class FakeComfy:
    """假的 ComfyUI：收上傳、收節點圖、回一張圖。記下送出去的東西讓測試看。"""

    def __init__(self, png: bytes, fail: str = ""):
        self.png, self.fail, self.graphs, self.uploads = png, fail, [], []

    class R:
        def __init__(self, data=None, content=b""):
            self._data, self.content = data, content

        def json(self):
            return self._data

        def raise_for_status(self):
            return None

    def post(self, url, json=None, timeout=None, files=None, data=None):  # noqa: A002
        if url.endswith("/upload/image"):
            self.uploads.append(files["image"][1])
            return self.R({"name": files["image"][0]})
        self.graphs.append(json["prompt"])
        return self.R({"prompt_id": "p1"})

    def get(self, url, timeout=None, params=None):
        if "/history/" in url:
            if self.fail:
                return self.R({"p1": {"status": {"status_str": "error", "messages": [["execution_error", {"exception_message": self.fail}]]}}})
            return self.R({"p1": {"status": {"completed": True}, "outputs": {"save": {"images": [{"filename": "a.png"}]}}}})
        return self.R(content=self.png)


def _png(size=(32, 32)) -> bytes:
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGBA", size, (10, 20, 30, 255)).save(out, "PNG")
    return out.getvalue()


def test_the_local_painter_sends_the_klein_graph_and_returns_the_image():
    """本機生圖（企劃者 2026-11-02）：參考圖走 ComfyUI 的上傳 API、節點圖是實際跑出四套形象的那一份
    （Flux2Scheduler＋BasicGuider，參考圖各縮到 1 MP 用 ReferenceLatent 串），畫布照長寬比。"""
    from tianxia.features.looks.studio_local import LocalPainter

    comfy = FakeComfy(_png())
    painter = LocalPainter(session=comfy, sleep=0)
    got = painter.paint("畫一個紅衣俠女", [_png(), _png()], "4:1", "2K")
    assert got == comfy.png
    g = comfy.graphs[0]
    assert g["sched"]["inputs"]["width"] == 2048 and g["sched"]["inputs"]["height"] == 512  # 4:1 的畫布
    assert g["sched"]["class_type"] == "Flux2Scheduler" and g["sampler"]["inputs"]["sampler_name"] == "euler"
    assert g["pos"]["inputs"]["text"] == "畫一個紅衣俠女"
    assert len(comfy.uploads) == 2 and g["guider"]["inputs"]["conditioning"] == ["rf1", 0]  # 兩張參考圖串起來
    assert painter.tries == 10  # 本機重畫不要錢：上限比雲端的 3 高


def test_a_broken_comfy_is_busy_not_a_failed_sheet():
    """ComfyUI 沒開、節點圖對不上：算「那邊忙」（這一張不算、下一輪再來），不要記成這一張畫壞了。"""
    from tianxia.features.looks.studio_local import LocalPainter

    with pytest.raises(studio.PaintBusy):
        LocalPainter(session=FakeComfy(_png(), fail="no such node"), sleep=0).paint("x", [], "3:2", "1K")

    class Dead(FakeComfy):
        def post(self, *a, **k):
            raise OSError("connection refused")

    with pytest.raises(studio.PaintBusy):
        LocalPainter(session=Dead(_png()), sleep=0).paint("x", [], "3:2", "1K")


def test_the_redraw_limit_comes_from_the_painter(on):
    """重畫上限由呼叫端給（雲端 3、本機 10）：work 照它數，停手那一筆也記那個數。"""
    game = _game(on)
    _move_order(on, game)
    jobs = studio.jobs(on, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG)
    assert jobs, "要有一張等著畫的"
    painted = []

    class Never:
        def paint(self, prompt, images, aspect, size):
            painted.append(1)
            return ART

    class No:
        def review(self, checklist, image, refs):
            return studio.Verdict(False, ["不行"], "redraw")

    out = studio.work(jobs[0], Never(), No(), cut, tries=5)
    assert not out.ok and out.painted == 5 and len(painted) == 5
    out = studio.work(jobs[0], Never(), No(), cut)  # 不給就是雲端那個上限
    assert out.painted == studio.MAX_TRIES == 3


def test_the_local_painter_redraws_from_scratch_instead_of_copying_the_failed_picture(on):
    """本機 klein 沒過就重新畫（同一份提示詞與參考圖），不把失敗的那張當第一張參考圖（2026-11-03 量：它會照抄，
    十次綁在一起；正式站 #494 的 hero_bare_fall 部署剪影之後還是十連掛）。雲端照舊照意見改。"""
    from tianxia.features.looks.studio_local import LocalPainter

    game = _game(on)
    _move_order(on, game)
    job = studio.jobs(on, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG)[0]
    critic = Critic([studio.Verdict(False, ["佛像多了一隻手"], "Remove the extra arm.")])
    painter = Painter()
    assert studio.work(job, painter, critic, cut, tries=3, fresh=True).ok
    assert painter.calls[1] == painter.calls[0] == (job.prompt, 1)  # 第二次跟第一次一模一樣：沒有上一張、沒有改法
    assert LocalPainter.fresh_retries is True and not getattr(Painter, "fresh_retries", False)


def test_the_outing_six_are_empty_handed_too(on):
    """企劃者 2026-11-03「走一趟不能不帶佩劍嗎」：十六張一律空手（定裝照、擂台十張、走一趟六張都是）。
    FB-8003 原本讓走一趟那六張加一把腰間佩劍，#29 的 hero_pickup 因此又十連掛（「有的格有劍、有的格沒有」）；
    那把劍沒有任何東西在用（手位表只算擂台，web/outing.js 不疊兵器），拿掉之後兩個死因一起消失。
    唯一要留的是：走一趟的參考圖身上有劍，生圖提示詞得明講那把劍不要抄。"""
    assert "holding NO weapon" in studio.PORTRAIT_PROMPT and "holds no weapon" in studio.CHECK_PORTRAIT
    game = _game(on)
    actions.order(game, "雪衣", "長髮飄飄的仙子", "look-ref-803")
    pid = orders.mine(Wallet(game.world.db), game._mall_owner())[0].pid
    admin = _admin(on, game.world)
    for sheet in orders.ARENA:
        actions.admin_upload(admin, pid, sheet, SHEET[sheet])
    (job,) = [j for j in studio.jobs(on, Wallet(game.world.db), actions.image_root(game), actions.WEB_IMG) if j.pid == pid]
    assert job.slot in orders.OUTING
    assert studio.GEAR_NONE in job.checklist  # 走一趟的清單也是空手
    assert "do NOT copy it" in job.prompt and "carries no weapon in any frame" in job.prompt
    assert not hasattr(studio, "GEAR_SWORD") and not hasattr(studio, "SAME_NOTE_SWORD")  # 佩劍那三段拿掉了
    for sheet in (*orders.ARENA, *orders.OUTING):  # 十六張的清單一個「劍」字都不該有
        check = studio.CHECK_SHEET.format(frames=orders.SHEETS[sheet], action=orders.ACTIONS[sheet], gear=studio.GEAR_NONE)
        assert "sword" not in check and studio.GEAR_NONE in check, sheet


# ── 畫坊紀錄與本機初篩（Joy 2026-12-13 盤點：一套形象平均畫 88 次，說不出哪幾張在燒；審圖每次都付錢）──


def test_every_draw_is_logged_with_where_it_stopped(on):
    game = _game(on)
    pid = _move_order(on, game)
    critic = Critic([studio.Verdict(False, ["有字"], "Remove the text.", usage={"model": "claude-opus-5-5", "input_tokens": 1000}),
                     studio.Verdict(True)])
    _tick(game, Painter(), critic, now="2026-12-13T14:00:00")
    log = actions.image_root(game) / studio.LOG_NAME
    rows = [__import__("json").loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert [(r["pid"], r["slot"], r["n"], r["stage"], r["ok"]) for r in rows] == [(pid, "art1", 1, "review", False),
                                                                                  (pid, "art1", 2, "review", True)]
    assert rows[0]["problems"] == ["有字"] and rows[0]["usage"]["input_tokens"] == 1000 and rows[0]["at"] == "2026-12-13T14:00:00"
    assert "usage" not in rows[1]


def test_a_cut_we_catch_ourselves_is_logged_as_mech_and_never_reviewed():
    job = studio.Job(kind="move", pid=1, folder="m1", slot="art1", label="大佛", prompt="p", checklist="c", aspect="1:1",
                     size="1K", refs=())

    def bad_cut(job, raw):
        raise studio.CutProblem(["第 1 格幾乎是空的"], "draw it")

    critic = Critic()
    got = studio.work(job, Painter(), critic, bad_cut, tries=2)
    assert [t["stage"] for t in got.tries] == ["mech", "mech"] and critic.seen == []


class _Screen:
    def __init__(self, ok):
        self.ok, self.calls = ok, 0
        self.model = "fake-vision"

    def check(self, frames, image, design):
        self.calls += 1
        return None if self.ok is None else studio.Verdict(self.ok, [] if self.ok else ["本機初篩：有一格手上拿著東西"], "empty hands",
                                                           by="screen")


SHEET_LIST = studio.CHECK_SHEET.format(frames=4, action="x", gear=studio.GEAR_NONE)


def test_the_screen_in_gate_mode_sends_back_without_paying_for_a_review():
    from tianxia.features.looks import studio_screen

    cloud = Critic()
    critic = studio_screen.ScreenedCritic(cloud, _Screen(False), studio_screen.GATE)
    v = critic.review(SHEET_LIST, b"img", [b"hat-boy", b"design"])
    assert not v.ok and v.by == "screen" and cloud.seen == []


def test_the_screen_in_shadow_mode_only_records_and_the_cloud_decides():
    from tianxia.features.looks import studio_screen

    cloud = Critic()
    critic = studio_screen.ScreenedCritic(cloud, _Screen(False))  # 預設只記不擋
    v = critic.review(SHEET_LIST, b"img", [b"hat-boy", b"design"])
    assert v.ok and v.screen == {"ok": False, "problems": ["本機初篩：有一格手上拿著東西"]} and len(cloud.seen) == 1


def test_the_screen_never_blocks_what_it_cannot_judge():
    from tianxia.features.looks import studio_screen

    cloud, screen = Critic(), _Screen(None)  # 叫不到、看不懂
    assert studio_screen.ScreenedCritic(cloud, screen, studio_screen.GATE).review(SHEET_LIST, b"i", [b"a", b"b"]).ok
    portrait = studio.CHECK_PORTRAIT.format(text="x")  # 定裝照、法相不篩
    s2 = _Screen(False)
    assert studio_screen.ScreenedCritic(Critic(), s2, studio_screen.GATE).review(portrait, b"i", [b"a"]).ok and s2.calls == 0


def test_no_screen_model_means_the_critic_is_unchanged(monkeypatch):
    from tianxia.features.looks import studio_screen

    monkeypatch.delenv(studio_screen.MODEL_ENV, raising=False)
    cloud = Critic()
    assert studio_screen.from_env(cloud) is cloud
    monkeypatch.setenv(studio_screen.MODEL_ENV, "gemma3:4b")
    wrapped = studio_screen.from_env(cloud)
    assert wrapped.mode == studio_screen.SHADOW and wrapped.screen.model == "gemma3:4b"


def test_the_ollama_screen_reads_the_three_answers():
    import json as _json

    from tianxia.features.looks import studio_screen

    class Resp:
        def __init__(self, got):
            self.got = got

        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": _json.dumps(self.got)}}

    class Session:
        def __init__(self, got):
            self.got, self.body = got, None

        def post(self, url, json, timeout):
            self.body = json
            return Resp(self.got)

    img = SHEET["hero_bare_idle"]
    ok = studio_screen.OllamaScreen("m", session=Session({"same_character": True, "holds_object": False, "has_text": False, "note": ""}))
    assert ok.check(4, img, img).ok
    s = Session({"same_character": False, "holds_object": True, "has_text": False, "note": "sword in frame 2"})
    bad = studio_screen.OllamaScreen("m", session=s).check(4, img, img)
    assert not bad.ok and len(bad.problems) == 2 and "sword in frame 2" in bad.fix and len(s.body["messages"][0]["images"]) == 2
    assert studio_screen.OllamaScreen("m", session=Session("not json")).check(4, img, img) is None


def test_the_stats_script_counts_per_sheet_reasons_cost_and_screen_agreement(monkeypatch):
    pytest.importorskip("scipy")  # studio_stats 經 studio_bench 讀切圖，要 scipy（畫坊程式才裝）
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / "scripts"))
    import studio_stats

    rows = [
        {"pid": 1, "kind": "look", "slot": "hero_bare_dodge", "n": 1, "stage": "mech", "ok": False, "problems": ["第 2 格幾乎是空的（只有 3 點）"]},
        {"pid": 1, "kind": "look", "slot": "hero_bare_dodge", "n": 2, "stage": "review", "ok": False, "problems": ["第3格手持長劍"],
         "usage": {"model": "claude-opus-5-5", "input_tokens": 1_000_000}, "screen": {"ok": False, "problems": []}},
        {"pid": 1, "kind": "look", "slot": "hero_bare_dodge", "n": 3, "stage": "review", "ok": True,
         "usage": {"model": "claude-opus-5-5", "output_tokens": 50_000}, "screen": {"ok": False, "problems": []}},
    ]
    text = studio_stats.report(rows)
    assert "共 3 次畫" in text and "$5.00" in text and "look:hero_bare_dodge: 3｜1｜0｜1｜1｜3.0" in text
    assert "兵器/物品 1" in text and "誤擋，改先擋會多畫）：1" in text and "省 $4.00" in text


def test_the_local_painter_gives_the_card_back_after_painting():
    from tianxia.features.looks.studio_local import LocalPainter

    class Session:
        def __init__(self, fail=False):
            self.fail, self.posts = fail, []

        def post(self, url, json=None, timeout=None, **kw):
            import requests

            if self.fail:
                raise requests.ConnectionError("down")
            self.posts.append((url, json))
            return type("R", (), {"status_code": 200})()

    s = Session()
    assert LocalPainter(url="http://x:8188", session=s).release()
    assert s.posts == [("http://x:8188/free", {"unload_models": True, "free_memory": True})]
    assert not LocalPainter(url="http://x:8188", session=Session(fail=True)).release()
