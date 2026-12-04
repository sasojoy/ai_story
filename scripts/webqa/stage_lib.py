"""Staging helpers for the throwaway servers, called from /__qa/py: same code on both sides.

No imports at the top: this file has to load on old commits too (reproductions), so anything newer goes through getattr inside the function that wants it.
"""
import importlib
import types


def _insight_fx():
    return importlib.import_module("tianxia.insight_fx")


def _state():
    return importlib.import_module("tianxia.state")


def skills_by_kind(content):
    out = {}
    for k, v in content.skills.items():
        kind = getattr(v, "kind", None) or getattr(v, "type", None) or getattr(v, "category", None)
        out.setdefault(str(kind), []).append(k)
    return out


def rich(chars, content, name, loc, level=30, gear=False):
    """gear: also the mount, the treasure and a full rack (wave B's walk stood on them; wave C's did not)."""
    Equipment, InsightFx = _state().Equipment, _state().InsightFx
    st = chars.load(name)
    p = st.player
    p.location, p.journey = loc, None
    st.pending_event = None
    p.stamina = 200
    p.joined_at = -1e9
    p.stats.update(str=12, agi=10, con=9, wis=8, lore=6, silver=88888, good=130, evil=0, fame=260, xinde=900)
    p.member.level, p.member.exp = level, 0
    p.stat_points = 6
    p.materials = {k: 9 for k in content.materials}
    p.weapon = Equipment(id="兵:1", name="寒鐵厚背刀", kind="刀", attribute="剛", tier=2, quality="中品", edge=80, tempers=1)
    p.armor = Equipment(id="甲:2", slot="armor", name="鎖子甲", attribute="柔", tier=2, quality="上品", edge=60)
    if gear:
        steeds, tre = list(content.gear.steeds), list(content.gear.treasures)
        p.mount = Equipment(id="騎:3", slot="mount", name=content.gear.steeds[steeds[0]].name, tier=1, quality="下品", edge=70, template=steeds[0])
        p.treasure = Equipment(id="寶:4", slot="treasure", name=content.gear.treasures[tre[0]].name, template=tre[0])
        p.rack = [
            Equipment(id="兵:5", name="短劍", kind="劍", attribute="快", tier=1, quality="下品", edge=100),
            Equipment(id="兵:6", name="虎頭槍", kind="槍", attribute="剛", tier=3, quality="上品", edge=35, tempers=2),
            Equipment(id="甲:7", slot="armor", name="皮甲", attribute="慢", tier=1, quality="下品", edge=20),
            Equipment(id="騎:8", slot="mount", name=content.gear.steeds[steeds[-1]].name, tier=2, quality="中品", edge=90, template=steeds[-1]),
            Equipment(id="寶:9", slot="treasure", name=content.gear.treasures[tre[1]].name, template=tre[1]),
        ]
    p.weapon_serial = 10
    p.arts = ["shouyi_jian", "shusheng_jian", "youxia_jian", "xingwu_dao", "yanghao_jue", "taiping_daoyin"]
    p.art_levels = {"shouyi_jian": 3, "shusheng_jian": 7, "yanghao_jue": 2}
    p.insights = ["feng", "huo", "shui", "shan", "haoran"]
    q = _insight_fx().QUALITIES
    p.insight_fx = {i: InsightFx(quality=q[min(n, len(q) - 1)], general={}) for n, i in enumerate(p.insights)}
    chars.save(st)
    return {"silver": p.stats["silver"], "level": level}


def arms_fit(chars, content, world, name):
    """batch 112: the first 求兵 (kind arms) this one sees on the board gets a fitting weapon in the rack (kind and attribute, not an original),
    so 交出… lights. Returns that bounty's id, or None when there is none (or the commit has no bounty_base). The saved state carries no
    board: the season's world (world.get_season(), as Game.sync puts it on the state) is what the board lists."""
    try:
        base = importlib.import_module("tianxia.core.bounty_base")
    except ImportError:
        return None
    st = chars.load(name)
    saved, st.world = st.world, world.get_season()
    b = next((x for x in base.visible(st, content) if x.kind == "arms"), None)
    st.world = saved
    if b is None:
        return None
    Equipment = _state().Equipment
    st.player.rack = [e for e in st.player.rack if e.id != "兵:11"] + [Equipment(id="兵:11", name="試用兵器", kind=b.weapon_kind, attribute=b.attribute, tier=1, quality="下品", edge=100)]
    st.player.weapon_serial = max(st.player.weapon_serial, 11)
    chars.save(st)
    return b.id


def place(chars, name, loc, **fields):
    st = chars.load(name)
    p = st.player
    p.location, p.journey = loc, None
    st.pending_event = None
    for k, v in fields.items():
        setattr(p, k, v)
    chars.save(st)
    return loc


def two_copies(chars, content, world, name):
    """feng and feng~2: one trait at layer 1 on each and a second trait on one, so merged cells are part lit."""
    fx, InsightFx = _insight_fx(), _state().InsightFx
    st = chars.load(name)
    p = st.player
    ins = content.insights["feng"]
    attribute = ins.attribute
    pool = fx.generals(content, attribute)
    a, b = pool[0], pool[1] if len(pool) > 1 else pool[0]
    p.insights = [i for i in p.insights if i not in ("feng", "feng~2")] + ["feng", "feng~2"]
    q = fx.QUALITIES
    p.insight_fx["feng"] = InsightFx(quality=q[1], general={a.key: 1})
    p.insight_fx["feng~2"] = InsightFx(quality=q[2], general={a.key: 1, b.key: 1})
    chars.save(st)
    return {"attribute": attribute, "traits": [a.key, b.key], "pool": len(pool)}


def divine_recipe(chars, content, world, name):
    """Materials and a place to forge the first of one of this season's divine recipes; the flow forges it through the server's own route. None when none is left."""
    fs = importlib.import_module("tianxia.forge_secrets")
    season = world.get_season()
    tianji = world.tianji()
    st = chars.load(name)
    p = st.player
    p.location, p.journey = "wan_city", None
    st.pending_event = None
    p.stats["silver"] = 88888
    for recipe in fs.active(content, tianji, season):
        if not recipe.divine or recipe.kind is None or world.lookup_gear_find(fs.key(recipe)) is not None:
            continue
        mains = [k for k, m in content.materials.items() if fs.fits(recipe.main, m)]
        auxes = [k for k, m in content.materials.items() if fs.fits(recipe.aux, m)]
        pair = next(((m, x) for m in mains for x in auxes if fs.match(content, tianji, recipe.slot, recipe.kind, m, x, season) is recipe), None)
        if pair is None:
            continue
        p.materials[pair[0]] = 9
        p.materials[pair[1]] = 9
        chars.save(st)
        return {"kind": recipe.kind, "main": pair[0], "aux": pair[1], "pattern": recipe.name}
    return None


def unnamed_divine(chars, world, name):
    """Batch 278: the divine originals this one forged and has not named yet (forge_secrets.unnamed_originals), as their ids. Read only:
    the flow names them through the server's own route (/api/menxia/name_divine, keep=True, the 沿用譜名 button). [] when the commit has none."""
    fs = importlib.import_module("tianxia.forge_secrets")
    if not hasattr(fs, "unnamed_originals"):
        return []
    return sorted(fs.unnamed_originals(chars.load(name), world))


def divine_originals(chars, world, name):
    """Batch 281: the divine originals this one carries anywhere (forge_secrets.owned_gear: worn, rack, held) that are not worn yet, as
    their ids. Read only: the flow puts one on through the server's own route (/api/menxia/wield), and the next sync the titles package
    wears 神器之主 on its own. [] when the commit has none.
    Batch 285: which pieces count is the titles package's own judgement (features/titles/rules.divine_owner: original, secret, no 無名
    in the name), asked one piece at a time as if it were the only one worn; a commit without divine_owner keeps the batch 281 test."""
    fs = importlib.import_module("tianxia.forge_secrets")
    if not hasattr(fs, "owned_gear"):
        return []
    try:
        owner = importlib.import_module("tianxia.features.titles.rules").divine_owner
    except (ImportError, AttributeError):
        owner = None
    p = chars.load(name).player
    worn = {id(x) for x in (p.weapon, p.armor) if x is not None}

    def counts(item):
        if owner is None:
            return getattr(item, "original", False) and getattr(item, "secret", None)
        one = types.SimpleNamespace(player=types.SimpleNamespace(weapon=item, armor=None))
        return owner(one)

    return sorted(item.id for item in fs.owned_gear(p) if id(item) not in worn and counts(item))


def mate(chars, content, world, name, cid="guanyu", why=None):
    """Batch 278: one historical figure taken into this one's 門下, so the 俠客頁's mates part has a face (xk_person, xk_teach, pr_release).
    Written straight into the state, the way the companions tests stage one (world.try_recruit + team.append): the public act:recruit
    rolls a chance on Game.rng, and the two sides' servers are not sure to roll the same. cid falls back to the first recruitable figure
    whose side fits (or has none) when it is not in this content or someone has him. The flow lets him go through the public
    /api/menxia/release. Returns the id, or None when nobody fits.
    Batch 281: the rest the way the real recruit does it (roster.attempt_recruit, roster.recruit, features/hire): the cap the companions
    switch sets (roster._capped), the starting arts and inner art from the content (roster._seed_starting_skills), into the party with
    team.add_to_team. 門下 full (try_recruit refused and nobody owns him): None, nothing written. A commit or content without those
    (no roster._capped, no config) keeps the batch 278 way.
    Batch 285: the real way also asks the real recruit's own checks, never a copy of them. roster.recruit_problem (side by
    ch.side_in(world), 門下 full; asked only while roster.on(content), as roster.recruit does; off, the side is compared as before):
    refused, it goes on to the next figure; 門下 full refuses every one, so None and nothing written. roster.historical_closed (no historical figure walks with
    anyone in a 五項屬性 season, season21) is asked and only said, not obeyed: obeyed, no figure is ever taken and the 門下 faces this
    stage is for are gone; the scene is one a player cannot reach there (said to the PM, batch 285). why (a list, optional) gets one
    line per reason met: "refused <id>" for each one recruit_problem turned down, "closed <id>" when the one taken is closed."""
    roster = importlib.import_module("tianxia.roster")
    team = importlib.import_module("tianxia.team")
    real = (getattr(content, "config", None) is not None and all(hasattr(roster, n) for n in ("_capped", "_seed_starting_skills", "owned_by"))
            and hasattr(team, "add_to_team"))
    gated = real and all(hasattr(roster, n) for n in ("recruit_problem", "on")) and roster.on(content)
    why = why if why is not None else []
    st = chars.load(name)
    p = st.player
    side = getattr(p, "faction", None)
    figures = content.characters
    pool = [cid] if cid in figures else []
    pool += [k for k, ch in figures.items() if k != cid]
    for k in pool:
        ch = figures[k]
        if not getattr(ch, "recruitable", False):
            continue
        if not gated and getattr(ch, "side", None) not in (None, side):
            continue
        if not real:
            if not world.try_recruit(k, p.name):
                continue
            if k not in p.team:
                p.team.append(k)
            chars.save(st)
            return k
        # the checks read the season off the state, as Game.sync puts it there (arms_fit); put back before anything else runs
        saved = getattr(st, "world", None)
        swapped = hasattr(world, "get_season")
        if swapped:
            st.world = world.get_season()
        try:  # batch 288: put back even when a check raises
            problem = roster.recruit_problem(st, content, world, k) if gated else None
            closed = hasattr(roster, "historical_closed") and roster.historical_closed(st, content, k)
        finally:
            if swapped:
                st.world = saved
        if problem is not None:  # side or 門下 full: the next one; full refuses every one, so the loop ends in None
            why.append(f"refused {k}")
            continue
        if closed:
            why.append(f"closed {k}")
        if not world.try_recruit(k, p.name, **roster._capped(content)):
            if roster.owned_by(world, k) is None:
                return None  # nobody has him: this one's 門下 is full
            continue
        roster._seed_starting_skills(world, k, ch)
        team.add_to_team(st, k)
        chars.save(st)
        return k
    return None


def persuade_errand(chars, content, name, figure, errand):
    """A persuade errand on the character, who then stands at its target (the way the errand tests give one). None if the errand is not in this content."""
    errands = importlib.import_module("tianxia.features.companions.errands")
    st = chars.load(name)
    st.player.affinities[figure] = 50
    errands.give(st, content, figure, errand)
    if not st.player.errands:
        return None
    e = st.player.errands[-1]
    st.player.location, st.player.journey = e.target, None
    st.pending_event = None
    chars.save(st)
    return {"id": e.id, "target": e.target}


def _wallet(world):
    return importlib.import_module("tianxia.wallet").Wallet(world.db)


def _owner(name):
    return importlib.import_module("tianxia.characters").name_key(name)


def give_ingots(world, now, names, amount):
    w = _wallet(world)
    for n in names:
        w.post(_owner(n), amount, "grant", f"qa-{n}-{now}", time=now)
    return True


def give_paid(world, now, names, amount, admin="QAadmin", note="qa 補儲值", ref="qa291paid"):
    """Batch 291: 元寶 (paid), the kind only top-ups bring. give_ingots posts a grant, which with mall.two_coins on (#358, week7 and
    season21) is 五銖 (gift), and the month card, a custom look and the look market take 元寶 only. The walk first asks the admin route
    /api/do/mall_reissue with coin paid (extra.mjs mall_buy); this is the same line mall.rules.adjust writes for it (reason reissue,
    ref admin:<ref>, the admin's name, the note, coin paid), for the tests and for a commit whose route turns the walk's admin away:
    a value the game makes itself, an admin pressing 補發 and picking 元寶. One ref a name, fixed: refs are unique in the ledger."""
    w = _wallet(world)
    for i, n in enumerate(names):
        w.post(_owner(n), amount, "reissue", f"admin:{ref}-{i}", time=now, admin=admin, note=note, coin="paid")
    return True


def look_order(world, content, name, look_name, now, made=False):
    """A custom look ordered by this character: still waiting for its pictures (it can be withdrawn), or made (it can go on the market). The sixteen sheets are not drawn, the row is only marked."""
    orders = importlib.import_module("tianxia.features.looks.orders")
    w = _wallet(world)
    pid, said = orders.place(content, w, _owner(name), look_name, "一身青衫的少年俠客", f"qa-{look_name}", now=now, day=1, season=world.get_season().number if hasattr(world.get_season(), "number") else 1)
    if pid is None:
        return {"pid": None, "said": said}
    if made:
        w.update_data(pid, status=orders.MADE, look_id=orders.look_id(pid))
        look_sheets(orders.look_id(pid))
    return {"pid": pid, "look": orders.look_id(pid)}


def look_sheets(look):
    """Batch 233: a made look's pictures sit beside the database (looks/<id>/); without them every page that draws it asks
    /api/looks/img/<id>/<sheet> and the console fills with 404s. Copy a shipped look's sheets (web/img/looks/baipao, the serving copy's
    own files) there, as a finished order would have them. Old commits without images_beside are left as they were.
    main.looks_ver is made of these files' times and sizes, and the base and head servers share the folder (their databases sit side by
    side): every file gets one fixed time, is written beside the folder and swapped in whole, and one already in place is left alone,
    so both walks read the same version whoever copies first. The folder is shared, so a copy made halfway through one walk shows in
    the other walk's main.looks_ver at whatever scene it is on: extra.mjs calls this first thing, before either walk reads a page."""
    import os
    import shutil
    from pathlib import Path
    actions = importlib.import_module("tianxia.features.looks.actions")
    if not hasattr(actions, "images_beside"):
        return
    root = actions.images_beside(importlib.import_module("tianxia.database").default_path())
    dest = root / look
    dest.mkdir(parents=True, exist_ok=True)
    fixed = 1_700_000_000
    for f in sorted(Path("web/img/looks/baipao").glob("*.*")):
        out = dest / f.name
        if out.is_file() and out.stat().st_size == f.stat().st_size and int(out.stat().st_mtime) == fixed:
            continue
        tmp = root / f".qa-{os.getpid()}-{f.name}"
        shutil.copyfile(f, tmp)
        os.utime(tmp, (fixed, fixed))
        try:
            os.replace(tmp, out)
        except PermissionError:  # Windows: the other server has the same file open, so it is already in place
            tmp.unlink(missing_ok=True)


def mvp_now(world, name, move="qa", move_name="試招"):
    """The round that just settled has this one as its best: picked by hand, a real one takes a gamble that came through with a move on, and the model is on a dead port here."""
    BattleMvp = importlib.import_module("tianxia.core.battle_base").BattleMvp

    def fn(b):
        p = b.participants[name]
        b.mvps.append(BattleMvp(round=b.round_number, name=name, faction=p.faction, move=move, move_name=move_name))
    world.mutate_battle(fn)
    return True


def chiefs(world):
    b = world.get_battle()
    return None if b is None else [[c.fid, c.name, c.faction, c.rank, round(c.neili), round(c.neili_cap), c.fallen_round, c.felled_by] for c in b.commanders]


def chief_pct(world, faction, rank, pct):
    def fn(b):
        c = next(c for c in b.commanders if c.faction == faction and c.rank == rank)
        c.neili = c.neili_cap * pct / 100
    world.mutate_battle(fn)
    return chiefs(world)


def chief_fall(world, faction, rank, by):
    def fn(b):
        c = next(c for c in b.commanders if c.faction == faction and c.rank == rank)
        c.neili = 0.0
        c.fallen_round = b.round_number
        c.felled_by = by
    world.mutate_battle(fn)
    return chiefs(world)


def knock_out(world, name):
    def fn(b):
        p = b.participants[name]
        p.neili = 0.0
        p.eliminated = True
    world.mutate_battle(fn)
    return 1


def battle_brief(world):
    b = world.get_battle()
    if b is None:
        return None
    return {"id": b.battle_id, "phase": b.phase, "round": b.round_number, "parts": list(b.participants), "opened": b.round.opened_real if b.round else None, "muster": b.muster_deadline_real}


# Batch 275: 地方大事 (features/difang, on in week7 and season21, no stamp): the first sync of a week opens that week's one affair in one
# region (actions.roll_week, seeded by the season and the week, so both sides open the same one). These put a walk account where it is.
def _difang_now(world):
    dw = getattr(world.get_season(), "difang", None)
    return dw.affairs[-1] if dw is not None and dw.affairs else None


def difang_here(chars, content, world, name):
    """Put name at this week's affair's place; None when no affair is open (an old commit, or nobody synced this week yet)."""
    try:
        rules = importlib.import_module("tianxia.features.difang.rules")
    except ImportError:
        return None
    a = _difang_now(world)
    d = rules.affairs().get(a.affair) if a is not None else None
    if d is None or d.get("place") not in content.locations:
        return None
    place(chars, name, d["place"])
    return {"affair": a.affair, "region": a.region, "place": d["place"], "act": a.act, "status": a.status}


def difang_away(chars, content, world, name):
    """Put name in a place outside this week's affair's region (sees only how far it got)."""
    a = _difang_now(world)
    if a is None:
        return None
    atlas = importlib.import_module("tianxia.atlas")
    for loc in sorted(content.locations):
        r = atlas.region_of(content, loc)
        if r is not None and r.id != a.region:
            place(chars, name, loc)
            return loc
    return None


def difang_fill(world):
    """This week's affair on its third act, one share short: the next strike ends it and the reward can be claimed."""
    def fn(season):
        dw = getattr(season, "difang", None)
        a = dw.affairs[-1] if dw is not None and dw.affairs else None
        if a is None or len(a.need) < 3:
            return
        a.act, a.got = 3, max(0, int(a.need[2]) - 1)
    world.mutate_season(fn)
    a = _difang_now(world)
    return None if a is None else {"act": a.act, "got": a.got, "need": list(a.need), "status": a.status}


# Batch 275: 門派論劍 (features/lunjian, on in week7 and season21): only someone in a sect sees it. A walk account is new and in no sect.
def sect(chars, content, name, sect_id=None):
    """Join name to sect_id (default: the first open sect) the way zongmen rules.join does; None when the content has no open sect."""
    ids = [s for s in sorted(getattr(content, "sects", {}) or {}) if content.sect_open(s)] if hasattr(content, "sect_open") else []
    sid = sect_id or (ids[0] if ids else None)
    if sid is None or sid not in ids:
        return None
    st = chars.load(name)
    try:
        importlib.import_module("tianxia.features.zongmen.rules").join(st.player, content, content.sects[sid])
    except (ImportError, AttributeError):
        st.player.sect = sid
    chars.save(st)
    return sid


def lunjian_when(content, world):
    """This week's 論劍 times in world seconds (draw: sign-up shuts and lots are drawn; fight), and the world time now."""
    try:
        rules = importlib.import_module("tianxia.features.lunjian.rules")
    except ImportError:
        return None
    calendar = importlib.import_module("tianxia.calendar")
    s = world.get_season()
    week = int(calendar.point(s.time, content, s).week)
    hour = float(calendar.cal_hour_seconds(content, s))
    return {"now": float(s.time), "week": week, "draw": rules.draw_at(week, content, s), "fight": rules.fight_at(week, content, s), "hour": hour,
            "wait": float(content.config.lunjian.judge_wait_hours) * hour}


def open_sects(content):
    """Batch 285: the open sects' ids, sorted (the list sect() picks its default from). Read only; [] when the content has none."""
    return [s for s in sorted(getattr(content, "sects", {}) or {}) if content.sect_open(s)] if hasattr(content, "sect_open") else []


def lunjian_next(content, world):
    """Batch 285: the first week from now that the season still has whose sign-up is open (its draw later than now), with its times as
    lunjian_when gives them. None when no such week is left (the fight would fall past the season's last week) or there is no 論劍.
    Read only: the flow gets there with the admin's fast forward."""
    t = lunjian_when(content, world)
    if t is None:
        return None
    rules = importlib.import_module("tianxia.features.lunjian.rules")
    calendar = importlib.import_module("tianxia.calendar")
    s = world.get_season()
    for week in range(t["week"], int(calendar.weeks(content, s)) + 1):
        draw = rules.draw_at(week, content, s)
        if draw > t["now"]:
            return dict(t, week=week, draw=draw, fight=rules.fight_at(week, content, s))
    return None


def junyi_when(content, world):
    """Batch 307: the councils of war still to come, in world seconds, the way the junyi package's actions._times and mine() see them:
    a meeting whose great event is off the timetable or already in the season's timeline is left out. Each row has the meeting's id,
    beat, the event's kind, open (the tent goes up), close (it rises), at (the event) and its sides, each with host and host_ok (the
    lord is on the figures table and active: mine() asks it too). Rows sorted by at; now is the season's time. None without the package.
    Only the timeline counts, as in _times: read it after the season opened and everyone synced once (an event already past is put on
    the timeline by the first catch-up). Read only."""
    try:
        rules = importlib.import_module("tianxia.features.junyi.rules")
    except ImportError:
        return None
    timetable = importlib.import_module("tianxia.timetable")
    figures = importlib.import_module("tianxia.figures")
    s = world.get_season()
    holder = types.SimpleNamespace(world=s)
    rows = []
    for m in rules.meetings():
        event = timetable.find(content, m["beat"])
        if event is None or event.id in s.timeline:
            continue
        at = float(timetable.when_in(s, content, event))
        open_at, close_at = rules.window(content.config.junyi, at)
        sides = {}
        for side, sd in m["sides"].items():
            host = sd.get("host")
            ok = host in content.figures and figures.state_of(holder, content, host).status == "active"
            sides[side] = {"host": host, "host_ok": bool(ok)}
        rows.append({"id": m["id"], "beat": m["beat"], "kind": getattr(event, "kind", None), "open": float(open_at), "close": float(close_at),
                     "at": at, "sides": sides})
    rows.sort(key=lambda r: r["at"])
    return {"now": float(s.time), "rows": rows}


def junyi_seat(world, meeting, side, beat=None):
    """Batch 307: one side's seat at one council (inside, away, said, tally, decided, adopted, told, form) and, with beat, what the
    council left for that event's battle (council[beat][side]: move, road, roles). Nobody has gone, sent word or seen one rise yet:
    WorldState.junyi is None, and that reads as the empty seat. Plain dicts and lists, keyed by characters.name_key. Read only."""
    s = world.get_season()
    jw = getattr(s, "junyi", None)
    seat = None if jw is None else jw.seats.get(f"{meeting}|{side}")
    fields = ("inside", "away", "said", "tally", "decided", "adopted", "told", "form")
    out = {f: None for f in fields}
    if seat is not None:
        dumped = seat.model_dump(mode="json") if hasattr(seat, "model_dump") else dict(vars(seat))
        out.update({f: dumped.get(f) for f in fields})
    council = None
    if beat is not None:
        c = (getattr(s, "council", None) or {}).get(beat) or {}
        council = c.get(side) if isinstance(c, dict) else None
        if council is not None and hasattr(council, "model_dump"):
            council = council.model_dump(mode="json")
    out["council"] = council
    return out


def junyi_words(content, meeting, side, text):
    """Batch 307: how the junyi package takes one sentence on the dead port: the hits per road the keyword fallback counts
    (judge.by_keys, over that side's keys in the content file) and the line the first checks would turn it away with (judge.FOREIGN,
    speech.word_problem at speak_max; "" when none). keys: the side's keywords as they are now (the walk builds its sentences from
    them). None without the package. Read only."""
    try:
        rules = importlib.import_module("tianxia.features.junyi.rules")
        judge = importlib.import_module("tianxia.features.junyi.judge")
    except ImportError:
        return None
    speech = importlib.import_module("tianxia.speech")
    m = next((x for x in rules.meetings() if x["id"] == meeting), None) or {}
    keys = (m.get("sides", {}).get(side) or {}).get("keys", {}) or {}
    hits = {r: sum(1 for k in ks if k and k in text) for r, ks in keys.items()}
    if not text:
        problem = ""
    elif judge.FOREIGN.search(text):
        problem = "foreign"
    else:
        problem = speech.word_problem(text, content, speech.MOTTO, int(content.config.junyi.speak_max)) or ""
    return {"hits": hits, "problem": problem, "keys": {r: list(ks) for r, ks in keys.items()}}
