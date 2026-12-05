import type { Metadata } from "next";
import LegalPage from "@/components/LegalPage";
import { PRIVACY_SECTIONS } from "@/lib/privacy";

export const metadata: Metadata = {
  title: "Privacy — Papyrus",
  description:
    "Uploads are never stored. What Papyrus Cloud caches, logs and counts, and the code that proves each statement.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Your files stay yours."
      answer="Here is what we keep."
      lede="Uploads are never stored. This page lists the few things Papyrus Cloud does cache, log and count, each tied to the code that does it."
      sections={PRIVACY_SECTIONS}
    />
  );
}
