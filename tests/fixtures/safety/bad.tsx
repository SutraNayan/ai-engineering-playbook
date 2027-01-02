// Unsafe code, one hole on each line that ends in a rule's name. tests/test_safety_rules.py
// checks that the playbook's own semgrep rules find every one. Nothing here ever runs.
import { createHash } from "node:crypto";
import { exec, execFile, execSync, spawn } from "node:child_process";
import * as all from "node:child_process";
import https from "node:https";
import { promisify } from "node:util";
import vm from "node:vm";

const cp = require("child_process");
const run = promisify(exec);

export const q1 = (n: string) => db.query("select * from leads where name = '" + n + "'"); // text-in-a-database-question
export const q2 = (n: string) => db.query(`select * from leads where name = '${n}'`); // text-in-a-database-question
export const q3 = async (n: string) => await db.query<Lead>(`select * from leads where name = '${n}'`); // text-in-a-database-question
export const q4 = async (n: string) => await db.query(`select * from leads where name = '${n}'`); // text-in-a-database-question
export const q5 = (n: string) => db.query<Lead>(`select * from leads where name = '${n}'`); // text-in-a-database-question
export const q6 = (n: string) => db.query({ text: `select * from leads where name = '${n}'` }); // text-in-a-database-question
export const q7 = (n: string) => db.each(`select * from leads where name = '${n}'`, () => {}); // text-in-a-database-question
export const q8 = (n: string) => db.$queryRawUnsafe(`select * from leads where name = '${n}'`); // text-in-a-database-question
export const q9 = (n: string) => this.database.query<Lead>(`delete from leads where name = '${n}'`); // text-in-a-database-question

export const c1 = (f: string) => exec(`ls ${f}`); // text-run-as-a-command
export const c2 = (f: string) => execSync("ls " + f); // text-run-as-a-command
export const c3 = (f: string) => all.exec("ls " + f); // text-run-as-a-command
export const c4 = (f: string) => cp.exec("ls " + f); // text-run-as-a-command
export const c5 = (f: string) => run(`ls ${f}`); // text-run-as-a-command
export const c6 = (f: string) => promisify(exec)(`ls ${f}`); // text-run-as-a-command
export const c7 = (f: string) => execFile("bash", ["-c", f]); // text-run-as-a-command
export const c8 = (f: string) => spawn("ls " + f, { shell: true }); // text-run-as-a-command

export const e1 = (x: string) => eval(x); // text-run-as-code
export const e2 = (x: string) => new Function(x); // text-run-as-code
export const e3 = (x: string) => Function(x); // text-run-as-code
export const e4 = (x: string) => window.eval(x); // text-run-as-code
export const e5 = (x: string) => setTimeout("go(" + x + ")", 1); // text-run-as-code
export const e6 = (x: string) => vm.runInNewContext(x); // text-run-as-code

export const P1 = ({ x }: { x: string }) => <p dangerouslySetInnerHTML={{ __html: x }} />; // text-shown-as-page-code
export const P2 = ({ x }: { x: string }) => <iframe srcDoc={x} />; // text-shown-as-page-code
export const p3 = (el: HTMLElement, x: string) => { el.innerHTML = x; }; // text-shown-as-page-code
export const p4 = (el: HTMLElement, x: string) => { el["innerHTML"] = x; }; // text-shown-as-page-code
export const p5 = (el: HTMLElement, x: string) => { el.innerHTML += x; }; // text-shown-as-page-code
export const p6 = (el: HTMLElement, x: string) => el.insertAdjacentHTML("beforeend", x); // text-shown-as-page-code
export const p7 = (x: string) => document.writeln(x); // text-shown-as-page-code
export const p8 = (r: Range, x: string) => r.createContextualFragment(x); // text-shown-as-page-code
export const p9 = (el: HTMLIFrameElement, x: string) => { el.srcdoc = x; }; // text-shown-as-page-code

export const k1 = (password: string) => createHash("sha256").update(password).digest("hex"); // password-kept-with-a-fast-hash
export const k2 = (password: string) => createHash("sha256").update(password, "utf8").digest("hex"); // password-kept-with-a-fast-hash
export const k3 = (user: User, salt: string) => createHash("sha256").update(salt + user.password).digest("hex"); // password-kept-with-a-fast-hash

export const s1 = new https.Agent({ rejectUnauthorized: false }); // safe-connection-switched-off
process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0"; // safe-connection-switched-off
export const s3 = (o: https.AgentOptions) => { o.rejectUnauthorized = false; }; // safe-connection-switched-off
export const k4 = (password: string) => hash("sha256", password); // password-kept-with-a-fast-hash
export const k5 = (pw: string) => createHash("sha256").update(pw).digest("hex"); // password-kept-with-a-fast-hash
export const p10 = (el: HTMLElement, x: string) => el.setHTMLUnsafe(x); // text-shown-as-page-code
