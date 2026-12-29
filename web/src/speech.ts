import type { Recipe } from "./types";
import { task } from "./format";

/** 추출하는 동안 들려줄 말. 화면은 '합니다'로 쓰지만 소리는 옆에서 말해 주듯 '해요'로 한다.
 * 물을 부을 양은 미리 알리고, 부을 때는 짧게 신호만 준다. 로스터가 적지 않은 방법(천천히, 가운데로 등)은 보태지 않는다. */
const END: [RegExp, string][] = [[/마지막 붓기$/, "마지막 물을 부어 주세요"], [/붓기$/, "부어 주세요"], [/젓기$/, "저어 주세요"], [/섞기$/, "섞어 주세요"], [/흔들기$/, "흔들어 주세요"], [/ 적시기$/, "를 적셔 주세요"], [/들이기$/, "들여 주세요"], [/추출$/, "추출해 주세요"]];
/** 로스터가 적은 방법을 소리로 읽기 좋게 바꾼다. */
export function aloud(how: string) {
  let s = how.replace(/^뜸 들이기, /, "").replace(/(\d+):(\d\d)/g, (_, m, x) => (+x ? `${m}분 ${+x}초` : `${m}분`)).replace(/(\d+)\/(\d+)/g, "$2분의 $1").replace(/(\d+)~(\d+)초/g, "$1초에서 $2초").replace(/(\d+)~(\d+)회/g, "$1, $2회").replace(/(\d)g/g, "$1그램").replace(/(\d)cm/g, "$1센티미터").replace(/(\d)%/g, "$1퍼센트");
  for (const [a, b] of END) if (a.test(s)) return s.replace(a, b);
  return s;
}
/** 단추로 넘기는 추출법에서는 부으려고 단추를 누른다. 그때 '40초 뒤에'라고 하면 늦으므로, 기다릴 시간이나 때는 앞 단계의 물을 붓고 나서 말한다. */
function wait(r: Recipe, i: number): { say: string; rest: string } | null {
  const how = r.mode === "steps" && i > 0 ? r.steps[i]?.label : undefined, m = how?.match(/^(?:([\d~]+초) (?:뒤에|기다렸다가)|(.+?(?:면|때))) (.*붓기)$/);
  return m ? { say: m[1] ? `${aloud(m[1])} 기다려 주세요` : `${aloud(m[2])} ${final(r, i) ? "마지막" : "다음"} 물을 부을게요`, rest: /^(마지막 )?붓기$/.test(m[3]) ? "" : m[3] } : null;
}
const final = (r: Recipe, i: number) => i > 0 && i === r.steps.length - 1;
/** 다음 물이 가까울 때. */
export const heads = (r: Recipe, i: number) => task(r, i).add <= 0 ? "곧 다음 차례예요" : `${final(r, i) ? "이제 마지막 물이에요" : "곧 다음 물이에요"}. ${r.steps[i].to_g}그램까지 부을 거예요`;
/** 부을 때. told는 heads로 양을 미리 알렸는가. */
export function pour(r: Recipe, i: number, told: boolean) {
  const { add, bloom, how } = task(r, i), g = r.steps[i].to_g, own = wait(r, i), h = own ? own.rest : how, way = h && aloud(h), after = wait(r, i + 1), then = after ? `. 그리고 ${after.say}` : "";
  if (add <= 0) return way || aloud(r.steps[i].label);
  if (bloom) return `${i ? "" : "시작할게요. "}${g}그램까지 부어 주세요. ${way ? `그리고 ${way}${then}` : after ? `그다음엔 뜸 들일게요. ${after.say}` : "그다음엔 잠깐 뜸 들일게요"}`;
  if (way) return `${i ? "" : "시작할게요. "}${way}. ${g}그램까지요${then}`;
  return (told ? `자, 부어 주세요. ${g}그램까지요` : i ? `${final(r, i) ? "마지막이에요. " : "이번엔 "}${g}그램까지 부어 주세요` : `시작할게요. ${g}그램까지 부어 주세요`) + then;
}
export const CLOSING = "거의 다 됐어요. 물이 다 빠지면 추출 끝을 눌러 주세요", STOP = "지금 멈춰 주세요", DONE = "다 내렸어요. 맛있게 드세요", EARLY = "여기서 마칠게요";
