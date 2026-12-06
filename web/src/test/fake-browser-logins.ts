// The hosts an agent's browser may still be signed in to, as both fakes answer them.
//
// It mirrors `server/routes_browser.py` and `browser/logins.py`: a browser that is up is
// asked, one that is down has what was written when it closed, and a profile no browser ever
// closed on has nothing to tell; of what a profile holds only host names and one moment each
// are told, the agent's own hosts in the order of its file, or, for an agent with none, the
// hosts that hold something, by name: the first fifty, and how many more there are.
import type { BrowserSignedIn } from "../api/types";

/** The hosts a browser may be signed in to, and how many more there are than are named. */
type SignedInTold = { logins: BrowserSignedIn[] | null; logins_more: number };

/** An agent with no hosts of its own is told of this many at most. */
export const TOLD = 50;

/** What the list is told of the agent a request is about. */
export interface LoginsAgent {
  id: string;
  /** The `browser_hosts` of its file. */
  hosts: string[];
  /** Its file asks for a browser, on a machine that has one to start. */
  reads: boolean;
  /** Its browser is up. */
  up: boolean;
}

/** A moment as the server writes one: UTC, to the second, with its offset spelled out. */
export const moment = (when: Date) => when.toISOString().replace(/\.\d{3}Z$/, "+00:00");

/** Whether a cookie for `host` is one a page of the agent's own host would be sent, or one a
 *  page under it set. */
function covers(pattern: string, host: string): boolean {
  const base = pattern.replace(/^\*\./, "");
  return host === base || host.endsWith(`.${base}`) || base.endsWith(`.${host}`);
}

export class FakeBrowserLogins {
  /** Answer as the server did before it had the list: neither key in what is read, and
   *  neither of the tools that came with it. */
  old = false;
  /** The server's clock, for a test that turns it. */
  now: () => Date = () => new Date();
  /** What each profile holds: when the last cookie that counts runs out, by host. */
  private held = new Map<string, Record<string, Date>>();

  /** The agent's profile holds these: each host with the moment its last cookie runs out. */
  signedIn(agentId: string, hosts: Record<string, Date>): this {
    this.held.set(agentId, { ...hosts });
    return this;
  }

  /** A browser on the agent's profile went down: from now on there is something written of
   *  what it held, were it nothing. */
  closed(agentId: string): void {
    if (!this.held.has(agentId)) this.held.set(agentId, {});
  }

  /** What is read of an agent's browser here: the hosts it may be signed in to and how many
   *  more of those there are. None of it from a server older than the list. */
  told(agent: LoginsAgent): Partial<SignedInTold> {
    return this.old ? {} : this.logins(agent);
  }

  private logins(agent: LoginsAgent): SignedInTold {
    const hosts = this.held.get(agent.id) ?? (agent.up ? {} : undefined);
    if (!agent.reads || hosts === undefined) return { logins: null, logins_more: 0 };
    const now = this.now();
    const live = Object.entries(hosts).filter(([, until]) => until > now);
    if (agent.hosts.length > 0) {
      const own = [...new Set(agent.hosts)].map((pattern) => {
        const last = live.filter(([host]) => covers(pattern, host)).map(([, until]) => until.getTime());
        return { host: pattern, until: last.length > 0 ? moment(new Date(Math.max(...last))) : null };
      });
      return { logins: own, logins_more: 0 }; // its own list is told whole
    }
    const named = live.sort(([a], [b]) => (a < b ? -1 : 1)).map(([host, until]) => ({ host, until: moment(until) }));
    return { logins: named.slice(0, TOLD), logins_more: Math.max(0, named.length - TOLD) };
  }
}
