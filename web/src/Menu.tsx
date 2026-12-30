import { bn, d, en, tr } from "./i18n";
import type { ReactNode } from "react";
import { Back, Camera, Clock, Cog, Cup, Search } from "./icons";
import { history } from "./coach";
import { canBrew, clock, MONTH, toolName } from "./format";
import type { Item } from "./types";

/** 폰의 아래쪽 메뉴. 원두가 하나라도 있을 때만 보인다. 태블릿과 PC는 원두함이 늘 옆에 있어 쓰지 않는다. */
export type Tab = "shelf" | "seek" | "log" | "set";
const ALL = { shelf: [tr`원두함`, Cup], seek: [tr`검색`, Search], log: [tr`기록`, Clock], set: [tr`설정`, Cog] } as const;
export function Nav({ tab, go, snap }: { tab: Tab; go: (t: Tab) => void; snap: () => void }) {
  const one = (t: Tab) => { const [name, Icon] = ALL[t]; return <button aria-current={tab === t ? "page" : undefined} onClick={() => go(t)}><Icon /><span>{name}</span></button>; };
  return <nav className="nav" aria-label={tr`메뉴`}>{one("shelf")}{one("seek")}<button className="shoot" onClick={snap}><i><Camera /></i><span>{tr`봉투 찍기`}</span></button>{one("log")}{one("set")}</nav>;
}
/** 상세와 결과 화면의 아래쪽 줄. 뒤로 가기와 그 화면의 할 일을 엄지가 닿는 곳에 둔다. */
export const BackBar = ({ onBack, children }: { onBack: () => void; children?: ReactNode }) => <div className="backbar"><button className="bk" onClick={onBack}><Back />{tr`뒤로`}</button>{children}</div>;

export const WORD = { good: tr`좋았음`, sour: tr`시었음`, bitter: tr`썼음` }, FLOW = { fast: tr`물이 빨리 빠짐`, ok: "", slow: tr`물이 느리게 빠짐` };
/** 내린 기록. 원두마다 흩어져 있던 것을 날짜로 모은다. */
export function Logs({ items, onBrew, onOpen }: { items: Item[]; onBrew: (i: Item, ri: number) => void; onOpen: (i: Item) => void }) {
  const all = items.flatMap((i) => history(i).map((h) => ({ i, h }))).sort((a, b) => b.h.at - a.h.at), day = (t: number) => { const n = Math.floor((new Date().setHours(0, 0, 0, 0) - new Date(t).setHours(0, 0, 0, 0)) / 864e5), d = new Date(t); return n <= 0 ? tr`오늘` : n === 1 ? tr`어제` : en ? `${d.getDate()} ${MONTH[d.getMonth()]}` : `${d.getMonth() + 1}월 ${d.getDate()}일`; };
  if (!all.length) return <p className="blank">{tr`원두를 내리면 여기에 모입니다`}</p>;
  return <div className="logs">{[...new Set(all.map((x) => day(x.h.at)))].map((on) => <section key={on}><h2>{on}</h2><ul>{all.filter((x) => day(x.h.at) === on).map(({ i, h }) => { const ri = i.card.recipes.findIndex((r) => toolName(r, i.card.recipes) === h.tool), ok = ri >= 0 && canBrew(i.card.recipes[ri]); return <li key={h.at}><button className="who" onClick={() => onOpen(i)}><b>{bn(i.card.bean)}</b><span>{[d(h.tool), h.log?.s && clock(h.log.s)].filter(Boolean).join(", ")}</span><em>{[h.word && WORD[h.word], h.log?.flow && FLOW[h.log.flow]].filter(Boolean).join(", ")}</em></button>{ok && <button className="main line" onClick={() => onBrew(i, ri)}>{tr`다시 내리기`}</button>}</li>; })}</ul></section>)}</div>;
}
type Go = "gear" | "link" | "move" | "safe";
export function Settings({ go, paired, gear, children }: { go: (s: Go) => void; paired: boolean; gear: string; children: ReactNode }) {
  const rows: [Go, string, string][] = [["gear", tr`내 장비`, gear || tr`드리퍼와 그라인더 고르기`], ["link", tr`기기 연결`, paired ? tr`연결됨` : tr`PC나 다른 폰과 함께 쓰기`], ["move", tr`새 폰으로 옮기기`, tr`원두함과 장비를 함께 옮기기`], ["safe", tr`분실 대비`, tr`폰이 없어도 원두함 되찾기`]];
  return <div className="setlist"><ul>{rows.map(([k, name, what]) => <li key={k}><button onClick={() => go(k)}><b>{name}</b>{what && <span>{what}</span>}</button></li>)}</ul>{children}</div>;
}
