import type { Metadata } from "next";
import Link from "next/link";
import Frame from "@/components/Frame";
import Ico, { type IconName } from "@/components/Ico";
import HostingTable from "@/components/HostingTable";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { HOSTED_LIMITS_SHORT } from "@/lib/limits";
import { DEV_PLAN_POINTS } from "@/lib/plans";
import { CONVERT_HREF, DEV_ACCESS_URL, GITHUB, TEAMS_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Pricing — Papyrus",
  description: "Papyrus Core is free and open source. Papyrus Cloud is free. Papyrus Dev is free in its private beta.",
};

const PLANS = [
  {
    name: "Papyrus Core",
    id: "plan-core",
    icon: "core" as IconName,
    price: "Free",
    per: "forever",
    line: "The open-source engine, on your machine.",
    points: ["Every format, no limits but yours", "CLI, Python, MCP, Docker", "Apache-2.0"],
    action: { label: "Get the source", href: GITHUB, primary: false },
  },
  {
    name: "Papyrus Cloud",
    id: "plan-cloud",
    icon: "cloud" as IconName,
    price: "Free",
    per: "no sign-up",
    line: "Papyrus in your browser, plus free tools, built on the open-source engine.",
    points: ["No account needed", HOSTED_LIMITS_SHORT, "Convert any public link", "Uploads never stored"],
    action: { label: "Convert a file", href: CONVERT_HREF, primary: true },
  },
  {
    name: "Papyrus Dev",
    id: "plan-dev",
    icon: "dev" as IconName,
    price: "Free",
    per: "private beta",
    line: "The engine as a hosted API. Sign in with GitHub to request access.",
    points: DEV_PLAN_POINTS,
    action: { label: "Request access", href: DEV_ACCESS_URL, primary: false },
  },
];

const QUESTIONS: [string, IconName, string][] = [
  [
    "Why is so much of it free?",
    "cost",
    "Papyrus Core is open source, so running it yourself will always be free. Cloud is free to use; sponsor slots on the free tools will pay for it once sponsors sign on. Dev will have paid plans for people who need more pages than the free one.",
  ],
  [
    "What will Dev's paid plans cost?",
    "dev",
    "Paid plans are coming. We'll publish prices once the beta has shown us what people use: monthly plans with pages included, and the Free plan stays. To get on the list, sign in and tell us what you need in the \"Need more?\" form on your dashboard.",
  ],
  [
    "Do you keep my files?",
    "privacy",
    "No. Uploads are converted in memory and discarded. The one thing cached is the result of converting a public link, for a day, so shared links stay fast.",
  ],
  [
    "Can my team get a private deployment?",
    "team",
    "Managed deployments for teams are planned. Tell us what you need and we'll talk.",
  ],
];

export default function PricingPage() {
  return (
    <>
      <SiteNav current="pricing" />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            Free to run.
            <span className="answer">Free to try.</span>
          </h1>
          <p className="lede">
            Every part of Papyrus is free today. Dev is in private beta on a Free plan, with paid plans
            coming; Core stays free for good.
          </p>
        </header>

        <section className="shell pricing-plans" aria-label="Plans">
          {PLANS.map((plan) => (
            <article className="plan" key={plan.name} id={plan.id}>
              <h2 className="plan-name">
                <Ico name={plan.icon} />
                {plan.name}
              </h2>
              <p className="plan-price">
                {plan.price} <span>{plan.per}</span>
              </p>
              <p className="plan-line">{plan.line}</p>
              <ul className="plan-points">
                {plan.points.map((point) => (
                  <li key={point}>
                    <Ico name="check" />
                    {point}
                  </li>
                ))}
              </ul>
              {plan.action.href.startsWith("/") ? (
                <Link className={plan.action.primary ? "btn" : "btn btn--ghost"} href={plan.action.href}>
                  {plan.action.label}
                </Link>
              ) : (
                <a className={plan.action.primary ? "btn" : "btn btn--ghost"} href={plan.action.href}>
                  {plan.action.label}
                </a>
              )}
            </article>
          ))}
        </section>

        <Frame rail="Side by side" icon="side" title="What each one gives you.">
          <HostingTable />
        </Frame>

        <Frame rail="Straight answers" icon="question" tone="sunk" title="Questions about cost.">
          <div className="qa">
            {QUESTIONS.map(([question, icon, answer]) => (
              <div key={question}>
                <h3>
                  <Ico name={icon} />
                  {question}
                </h3>
                <p>{answer}</p>
              </div>
            ))}
          </div>
          <div className="close-actions">
            <a className="btn btn--ghost" href={TEAMS_URL}>
              <Ico name="team" />
              Ask about a team deployment
            </a>
          </div>
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
