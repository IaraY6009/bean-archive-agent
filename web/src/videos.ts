import { d, rn, tr } from "./i18n";
import type { Card, Recipe } from "./types";
import { toolsOf } from "./gear";
import data from "../../data/videos.json";

/** 로스터나 도구 회사가 자기 채널에 올린 추출 영상. 공식 채널인지와 영상이 열리는지 확인한 것만 있다(data/videos.json, ingest/videos.py). ice: 0 뜨거운 것, 1 아이스, 2 둘 다. bean: 그 원두의 번호, other는 목록에 없는 원두. */
type Video = { id: string; title: string; channel: string; roaster?: string; maker?: string; tool?: string; method: string; ice: number; lang?: string; bean?: string };
const ALL = data as Video[], LANG: Record<string, string> = { en: tr`영어`, ja: tr`일본어`, de: tr`독일어`, cs: tr`체코어`, sk: tr`슬로바키아어`, sl: tr`슬로베니아어`, fr: tr`프랑스어` };
const MORE = [/UFO/, /드웰/, /델터/, /에이프릴/, /카펙 플라워/, /디셈버/, /킨토/, /알파/];
const kin = (tool: string) => [...toolsOf({ tool } as Recipe).map((t) => t.id), ...MORE.filter((m) => m.test(tool)).map(String)];

/** 이 추출법에 맞는 영상을 둘까지. 이 원두의 영상, 같은 도구의 영상, 도구를 가리지 않은 영상, 도구 회사의 영상 하나 순이다. 도구나 온도(아이스)가 다른 것은 내지 않는다. */
export function videosFor(c: Card, r: Recipe) {
  const ice = r.tool.includes("아이스") ? 1 : 0, its = kin(r.tool), any = /^드리퍼/.test(r.tool), drip = r.method === "filter" && !/프레스|모카포트|체즈베|커피메이커|클레버/.test(r.tool);
  const rank = (v: Video) => {
    if (v.method !== r.method || (v.ice !== 2 && v.ice !== ice)) return 9;
    const fits = v.tool ? kin(v.tool).some((k) => its.includes(k)) || (any && !v.maker && /V60/.test(v.tool)) : r.method === "espresso" || drip;
    if (!fits) return 9;
    if (v.maker) return 5;
    return v.roaster !== c.bean.roaster ? 9 : v.bean === c.id ? 0 : (v.tool ? 1 : 2) + (v.bean ? 2 : 0);
  };
  const all = ALL.map((v) => ({ v, k: rank(v) })).filter((x) => x.k < 9).sort((a, b) => a.k - b.k || +!!a.v.lang - +!!b.v.lang);
  return all.filter((x, i) => i === all.findIndex((y) => y.k === 5) || x.k < 5).slice(0, 2).map(({ v }) => ({
    id: v.id, title: v.title,
    by: [v.maker ? d(v.maker) : rn(c.bean), v.lang && LANG[v.lang], v.maker ? tr`도구 쓰는 법` : v.bean && v.bean !== c.id && tr`다른 원두로 내리는 영상`].filter(Boolean).join(", "),
  }));
}
