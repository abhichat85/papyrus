import { DocsLayout } from "fumadocs-ui/layouts/docs";
import { source } from "@/lib/source";
import { GITHUB, WEB_URL } from "@/lib/site";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <DocsLayout
      tree={source.getPageTree()}
      nav={{ title: <span className="docs-wordmark">Papyrus <span>docs</span></span>, url: "/quickstart" }}
      githubUrl={GITHUB}
      links={[{ text: "Papyrus site", url: WEB_URL, external: true }]}
      themeSwitch={{ enabled: false }}
    >
      {children}
    </DocsLayout>
  );
}
