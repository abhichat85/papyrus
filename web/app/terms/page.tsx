import type { Metadata } from "next";
import LegalPage from "@/components/LegalPage";
import { TERMS_SECTIONS } from "@/lib/privacy";

export const metadata: Metadata = {
  title: "Terms — Papyrus",
  description:
    "The rules for using Papyrus Cloud: acceptable use, no warranty, limits that may change, and the open-source license for the code.",
  alternates: { canonical: "/terms" },
};

export default function TermsPage() {
  return (
    <LegalPage
      title="Plain terms"
      answer="for a free service."
      lede="Use Papyrus Cloud for lawful work and within its limits. It comes as it is, and the code is open source."
      sections={TERMS_SECTIONS}
    />
  );
}
