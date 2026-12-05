import { getNav } from "@/lib/docs-nav";
import { searchEntries } from "@/lib/nav";
import { GITHUB, WEB_URL } from "@/lib/site";
import { Sidebar } from "@/components/sidebar";
import { TopBar } from "@/components/top-bar";

export default function Layout({ children }: { children: React.ReactNode }) {
  const nav = getNav();
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <TopBar nav={nav} entries={searchEntries(nav)} webUrl={WEB_URL} githubUrl={GITHUB} />
      <div className="docs-frame">
        <Sidebar nav={nav} />
        {children}
      </div>
    </>
  );
}
