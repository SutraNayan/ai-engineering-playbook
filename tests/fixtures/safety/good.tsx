// Safe ways to write the same things. tests/test_safety_rules.py checks that the playbook's own
// semgrep rules stop none of them: a false alarm teaches people to ignore the real ones.
import { createHash } from "node:crypto";
import { exec, execFile, spawn } from "node:child_process";
import DOMPurify from "dompurify";

const COLUMNS = "id, name";
const LIMIT = 20;

export const q1 = (n: string) => db.query("select * from leads where name = $1", [n]);
export const q2 = async (n: string) => await db.query<Lead>("select * from leads where name = $1", [n]);
export const q3 = (n: string) => sql`select * from leads where name = ${n}`;
export const q4 = (n: string) => db.execute(sql`select * from leads where name = ${n}`);
export const q5 = () => db.query(`select ${COLUMNS} from leads limit ${LIMIT}`);
export const q6 = (ids: string[]) => db.query(`select * from leads where id in (${ids.map(() => "?").join(",")})`, ids);
export const q9 = (ids: string[]) => db.query(`select * from leads where id in (${ids.map((_, i) => `$${i + 1}`).join(", ")})`, ids);
export const q7 = new Map([["select 1 from", 1]]).get("select " + 1 + " from");
export const q8 = (id: string) => api.get(`/update/${id}`);

export const c1 = (x: string) => execFile("ls", [x]);
export const c2 = () => exec("ls");
export const c3 = (x: string) => spawn("ls", [x]);
export const c4 = (x: string) => /a(b)/.exec(x);

export const e1 = (x: string) => setTimeout(() => go(x), 1);
export const e2 = (go: () => void) => setTimeout(go, 1);

export const P1 = ({ x }: { x: string }) => <p dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(x) }} />;
export const P2 = ({ d }: { d: object }) => <script dangerouslySetInnerHTML={{ __html: JSON.stringify(d).replaceAll("<", "\\u003c") }} />;
export const P3 = ({ d }: { d: object }) => <script dangerouslySetInnerHTML={{ __html: JSON.stringify(d).replace(/</g, "\\u003c") }} />;
export const p4 = (el: HTMLElement) => { el.innerHTML = ""; };
export const p5 = (el: HTMLElement, x: string) => { el.textContent = x; };
export const p6 = (el: HTMLElement, x: string) => { el.innerHTML = DOMPurify.sanitize(x); };

export const k1 = (passwordResetToken: string) => createHash("sha256").update(passwordResetToken).digest("hex");
export const k2 = (file: string) => createHash("sha256").update(file).digest("hex");
export const k3 = (password: string) => bcrypt.hash(password, 12);

export const q10 = (ids: string[]) => { const placeholders = ids.map(() => "?").join(","); return db.query(`select * from leads where id in (${placeholders})`, ids); };
export const q11 = (n: number) => db.query(`select * from leads where id in (${Array(n).fill("?").join(",")})`, []);
export const q12 = (page: string) => db.query(`select * from leads limit ${Number(page)}`);
export const q13 = (n: number) => t.get(`Delete from ${n} baskets`);

export const P7 = ({ x }: { x: string }) => { const clean = DOMPurify.sanitize(x); return <p dangerouslySetInnerHTML={{ __html: clean }} />; };
export const P8 = ({ x }: { x: string }) => <p dangerouslySetInnerHTML={{ __html: sanitizeHtml(x) }} />;
export const P9 = ({ x }: { x: string }) => { const clean = sanitizeHtml(x); return <p dangerouslySetInnerHTML={{ __html: clean }} />; };

process.env.NODE_TLS_REJECT_UNAUTHORIZED = "1";
