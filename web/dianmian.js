/* 天下大勢的網頁前端：擂台、打點、懸賞榜的頁首（功能包 tianxia/features/dianmian/；介面檢查 2026-12-26）。說明見 app.js 檔頭。
 *
 * 只換這三間店最上面那一段：開關（main.dianmian）開著時，殼的 shopHtml 把它們交給 dmShopHtml。
 * 頁首跟鐵匠鋪、萬寶閣同一套：一幅滿版的圖、左上「出店」、右上錢或次數、大字店名與朱印、底下掌櫃那一句；
 * 圖底下照舊是各店自己的那一塊（arenaHtml、dadianHtml、boardHtml 畫的，按的都是原本的鈕），底色也照舊（擂台紅、打點墨綠、榜的木板）。
 * 圖頭畫在捲的那一層（.shop-col）最上面：往下捲就捲走，底下那一排分頁照舊釘在底。
 * 擂台打到一半（shop.fight）、懸賞榜替一張求兵挑東西（shop.picked）不換：那兩個畫面左上是認輸、回榜，照舊。
 */
"use strict";

  const DM_KINDS = {
    arena: { sign: "擂台", seal: "比武", art: "events/fight.webp" }, // 待 joy 潤：朱印兩字
    dadian: { sign: "打點", seal: "門路", art: "events/office.webp" }, // 待 joy 潤
    board: { sign: "懸賞榜", seal: "告示", art: "events/town.webp" }, // 待 joy 潤
  };

  const dmOn = (shop) => !!(S.main && S.main.dianmian && S.main.dianmian.on && shop && DM_KINDS[shop.shop] && !shop.fight && !shop.picked);

  // 招牌上的地名：「潁川郡（陽翟）懸賞榜」去掉店名那一截；擂台、打點的招牌沒有地名
  const dmPlace = (shop, sign) => String(shop.sign || "").replace(sign, "").replace(/^江湖$/, "").trim();

  function dmHeroHtml(shop) {
    const d = DM_KINDS[shop.shop];
    const purse = shop.purse ? esc(shop.purse) : `<em>銀</em>${(shop.silver | 0).toLocaleString("en-US")}`;
    const place = dmPlace(shop, d.sign);
    return `<section class="dm-hero"><img class="dm-art" src="/static/img/${d.art}" alt="">
      <div class="dm-top"><button class="dm-out" data-act="choose" data-id="${esc(shop.back)}">‹ 出店</button><span class="dm-purse">${purse}</span></div>
      <div class="dm-pl"><h1>${d.sign}</h1><span class="dm-seal" aria-hidden="true">${[...d.seal].join("<br>")}</span>${place ? `<small>${esc(place)}</small>` : ""}</div></section>`;
  }

  // 掌櫃那一句：打點的掮客那一句照舊不在詞中間斷（sayHtml，FB-433）
  function dmSayHtml(shop) {
    if (!shop.line) return "";
    const said = shop.said ? ` ${esc(shop.said)}` : "";
    return `<p class="dm-say${said}">${shop.shop === "dadian" ? sayHtml(shop.line) : esc(shop.line)}</p>`;
  }

  function dmShopHtml(shop) {
    const kind = shop.shop;
    const body = kind === "arena" ? arenaHtml(shop) : kind === "dadian" ? dadianHtml(shop) : boardHtml(shop);
    const head = dmHeroHtml(shop) + dmSayHtml(shop);
    const at = body.indexOf('<div class="shop-col">');
    const inner = at < 0 ? head + body : body.slice(0, at + 22) + head + body.slice(at + 22);
    return `<div class="shop-layer shop-${esc(kind)} dm" role="dialog" aria-label="${esc(shop.sign)}">${inner}</div>`;
  }
