"""儲值的規則：開不開、面額、單號、入帳（純函式與資料庫；不讀時鐘、不連網路）。

入帳只有一條路 credit()：Xsolla 的付款 webhook、之後的管理者補入帳都走它。元寶記在遊戲資料庫的帳本（核心 wallet），
原因 topup、編號 topup:<單號>（表上 UNIQUE：同一張單入第二次什麼都不寫），多送的那一份編號 topup:<單號>:bonus。
"""
from __future__ import annotations

import secrets

from tianxia.wallet import GIFT, PAID, Wallet

from . import keys as keyfile

REF = "topup:{}"
BONUS_REF = "topup:{}:bonus"
NOTE = "儲值 {amt} 元"  # 帳上那一行（玩家的紀錄頁看得到）；待 joy 潤
BONUS_NOTE = "儲值加贈"  # 待 joy 潤
TAKE_REF = "topup:{}:refund"  # 退款扣回（元寶那一列；送的那一種接 ":gift"）
TAKE_NOTE = "儲值退款扣回"  # 待 joy 潤


def on(content) -> bool:
    """開關：商城開著而且儲值開著（萬寶閣關著時儲值沒地方畫、也沒地方花）。金鑰讀不讀得到另外看 ready。"""
    return bool(content.config.mall.enabled and content.config.topup.enabled)


def ready(content, path=None) -> dict | None:
    """開著而且金鑰讀得到：回金鑰；不然 None。"""
    return keyfile.read(path) if on(content) else None


def packs(content) -> list[dict]:
    return [p.model_dump() for p in content.config.topup.packs]


def pack(content, pack_id: str) -> dict | None:
    return next((p for p in packs(content) if p["id"] == pack_id), None)


def new_order_no(now: float) -> str:
    """T＋時間（十六進位）＋8 個亂數字：英數、20 字內，照時間排得出先後、猜不到別人的單。"""
    return f"T{int(now):x}{secrets.token_hex(4)}"


def owner_of(db, account_id: int) -> str | None:
    """帳號現在綁的角色（錢包的主人＝accounts.character_key）；還沒建角色、帳號不在都是 None。入帳那一刻才查：開單之後改了名照樣入對人。"""
    with db.snapshot() as conn:
        row = conn.execute("SELECT character_key FROM accounts WHERE id = ?", (int(account_id),)).fetchone()
    return row[0] if row is not None and row[0] else None


def credit(db, order: dict, at: float) -> str:
    """把這張單的元寶入帳。回 "credited"（這一次入的）、"already"（早就入過）、"no_owner"（帳號沒有角色，等管理者處理）。
    兩筆（本體與加贈）在同一筆交易裡：要嘛都入、要嘛都沒入。"""
    owner = owner_of(db, order["account_id"])
    if owner is None:
        return "no_owner"
    wallet = Wallet(db)
    no = order["order_no"]
    with db.transaction():
        done = wallet.post(owner, int(order["coins"]), "topup", REF.format(no), time=at, note=NOTE.format(amt=order["amt"]), coin=PAID)
        if int(order.get("bonus") or 0) > 0:
            wallet.post(owner, int(order["bonus"]), "topup", BONUS_REF.format(no), time=at, note=BONUS_NOTE, coin=order["bonus_coin"])
    return "credited" if done else "already"


def credited(db, order_no: str) -> bool:
    return Wallet(db).has_ref(REF.format(order_no))


def take_back(db, order: dict, at: float) -> tuple[str, int, int]:
    """Xsolla 退了款：把這張單入的元寶（本體＋加贈）扣回。回 (結果, 扣回幾個, 還差幾個)：
    結果 "taken"（這一次扣的）、"already"（早就扣過）、"none"（這張單沒入過帳，沒東西好扣）、"no_owner"（帳號沒有角色）。
    餘額不准扣成負的（核心 wallet）：已經花掉的那一部分扣不回，算在「還差」，記在單上等管理者看。編號 topup:<單號>:refund 只寫一次。"""
    owner = owner_of(db, order["account_id"])
    if owner is None:
        return "no_owner", 0, 0
    no = order["order_no"]
    wallet = Wallet(db)
    if not wallet.has_ref(REF.format(no)):
        return "none", 0, 0
    if wallet.has_ref(TAKE_REF.format(no)):
        return "already", 0, 0
    want = {PAID: int(order["coins"]), GIFT: 0}
    bonus = int(order.get("bonus") or 0)
    if bonus and wallet.has_ref(BONUS_REF.format(no)):
        kind = order.get("bonus_coin") or PAID
        want[kind] = want.get(kind, 0) + bonus
    take = {c: min(n, max(0, wallet.balance(owner, c))) for c, n in want.items()}
    with db.transaction():
        if not wallet.post(owner, -take[PAID], "revoke", TAKE_REF.format(no), time=at, note=TAKE_NOTE, coin=PAID):
            return "already", 0, 0
        if want[GIFT]:
            wallet.post(owner, -take[GIFT], "revoke", TAKE_REF.format(no) + ":gift", time=at, note=TAKE_NOTE, coin=GIFT)
    taken = sum(take.values())
    return "taken", taken, sum(want.values()) - taken
