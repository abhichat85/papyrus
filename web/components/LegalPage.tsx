import Frame from "@/components/Frame";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { LAST_UPDATED, type LegalSection } from "@/lib/privacy";

/** The shared body of /privacy and /terms: a heading, a date, and the sections as frames. */
export default function LegalPage({
  title,
  answer,
  lede,
  sections,
}: {
  title: string;
  answer: string;
  lede: string;
  sections: LegalSection[];
}) {
  return (
    <>
      <SiteNav />
      <main>
        <header className="shell pricing-head">
          <h1 className="display">
            {title}
            <span className="answer">{answer}</span>
          </h1>
          <p className="lede">{lede}</p>
          <p className="legal-date">Last updated {LAST_UPDATED}</p>
        </header>
        {sections.map((section, index) => (
          <Frame
            key={section.id}
            id={section.id}
            rail={section.rail}
            icon={section.icon}
            tone={index % 2 ? "sunk" : "raised"}
            title={section.title}
          >
            <div className="legal">
              {section.paragraphs.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))}
              {section.items ? (
                <ul>
                  {section.items.map((item) => (
                    <li key={item.lead}>
                      <strong>{item.lead}</strong> {item.text}
                    </li>
                  ))}
                </ul>
              ) : null}
              {section.after?.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
            </div>
          </Frame>
        ))}
      </main>
      <SiteFooter />
    </>
  );
}
