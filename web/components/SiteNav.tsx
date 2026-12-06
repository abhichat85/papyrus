import SiteNavBar, { type NavCurrent } from "@/components/SiteNavBar";

/** GitHub stars, cached for an hour. Hidden while there are none to show. */
async function stars(): Promise<number | null> {
  try {
    const response = await fetch("https://api.github.com/repos/abhichat85/papyrus", {
      headers: { accept: "application/vnd.github+json" },
      next: { revalidate: 3600 },
    });
    if (!response.ok) return null;
    const count = (await response.json()).stargazers_count;
    return typeof count === "number" && count > 0 ? count : null;
  } catch {
    return null;
  }
}

/** The one navigation bar, the same on every page, with the GitHub star count (SiteNavBar). */
export default async function SiteNav({ current }: { current?: NavCurrent }) {
  return <SiteNavBar current={current} count={await stars()} />;
}
