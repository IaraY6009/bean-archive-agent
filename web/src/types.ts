export type Step = { t: number | null; to_g: number; label: string };
type Mode = "timed" | "steps" | "shot" | "plain" | "source";
export type Recipe = { method: "filter" | "espresso"; tool: string; dose_g: number | null; water_g: number | null; yield_g: number[] | null; temp_c: number[] | null; time_s: number[] | null; grind: string | null; ratio: string | null; note?: string | null; style?: string | null; steps: Step[]; scope: "bean" | "roaster"; shared_by: number; mode: Mode; evidence: string; source?: { label: string; url: string }; problems?: string[]; own?: true; base?: string; at?: number; why?: string; clicks?: [number, number]; did?: string[] };   // own: 사용자가 고친 것. base는 바탕이 된 추출법
export type Word = "good" | "sour" | "bitter";
export type Taste = { at: number; word: Word; tool: string };
/** 간 원두나 다 내린 뒤의 가루 사진에서 본 것. 모르는 것은 없다. */
export type Look = { dust?: "many" | "few"; surface?: "mud" | "grain"; shape?: "flat" | "crater" | "slope"; wall?: "much" | "little"; water?: "yes" };
/** 한 번 내린 기록. at은 맛 기록과 같은 시각, s는 사람이 끝낼 때까지 잰 초, clicks는 코만단테 클릭이다. */
export type Log = { at: number; tool: string; s?: number; flow?: "fast" | "ok" | "slow"; clicks?: [number, number]; grinder?: string; look?: Look };
export type Bean = { roaster: string; roaster_ko: string; country: string | null; roaster_en?: string | null; name: string; name_ko: string; name_en?: string | null; kind: string | null; origin: string | null; process: string | null; unstated?: string[] | null; partial?: string[] | null; notes: string | null; ended: boolean; seen?: string | null };
export type Card = { id: string; tier: "official" | "bag"; bean: Bean; source: { url: string | null; label: string; checked: string }; recipes: Recipe[] };
export type Item = { item: number; version: number; saved: number; brewed: number | null; brews: number; card: Card; roasted?: string | null; left?: number | null; mine?: Recipe[]; tastes?: Taste[]; logs?: Log[]; jots?: Record<string, string> };   // jots: 레시피마다 적은 메모. 이름은 mine.ts의 spotOf
export type Brief = { id: string; roaster: string; roaster_ko: string; roaster_en?: string | null; name: string; name_ko: string; name_en?: string | null; origin: string | null; process: string | null; country: string; ended: boolean; methods: string[]; recipe?: Recipe; why?: string[]; more?: boolean; taste?: string; bare?: boolean };
export type StepEvent = { type: "step"; text: string; tool: string | null; detail: string | null; ms: number };
/** query: 봉투에서 읽었거나 방금 찾은 말. 결과 화면의 검색 칸에 채운다. bean: 이름만 아는 원두 */
export type Result = { roasted?: string } & (({ type: "saved"; existing: boolean } & Item) | { type: "choose"; text: string; candidates: Brief[]; query?: string; read?: unknown } | { type: "back"; text: string; query?: string; read?: unknown; candidates?: Brief[] } | { type: "none"; text: string; query: string; vague?: boolean; bean?: Brief; refs?: Brief[]; read?: unknown; candidates?: Brief[] } | { type: "error"; text: string; query?: string });
