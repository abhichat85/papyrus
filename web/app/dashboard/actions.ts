"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { currentAccount, signOut } from "@/auth";
import { clearAccountHint } from "@/lib/server/account-hint";
import { trackServer } from "@/lib/analytics";
import { createKey, deleteAccount, MAX_ACTIVE_KEYS, MAX_NAME_LENGTH, requestAccess, revokeKey } from "@/lib/server/dev";

/**
 * The dashboard's server actions. Each one reads the account from the
 * session, never from the form, so a key id or an email in a request can
 * only ever touch the signed-in account's own rows.
 */

/** The phrase the account deletion form asks for. */
const DELETE_PHRASE = "delete my account";

async function viewer(): Promise<{ id: number; email: string | null }> {
  const account = await currentAccount();
  if (!account) redirect("/signin");
  // A valid cookie for a deleted account: clear it rather than act on it.
  if (account === "gone") {
    await clearAccountHint();
    await signOut({ redirectTo: "/signin" });
  }
  if (!account || account === "gone") redirect("/signin");
  return { id: account.id, email: account.email };
}

const text = (form: FormData, field: string) => {
  const value = form.get(field);
  return typeof value === "string" ? value : "";
};

export type CreateKeyState = { key?: string; error?: string };

const CREATE_ERRORS = {
  not_invited: "Creating keys needs an invite. Request access below and we'll let you know when you're in.",
  too_many_keys: `You have ${MAX_ACTIVE_KEYS} active keys, the most the Free plan allows. Revoke one to create another.`,
  name_required: "Give the key a name, like “laptop” or “staging”.",
  name_too_long: `Keep the key name to ${MAX_NAME_LENGTH} characters or fewer.`,
  name_invalid: "Key names can't contain line breaks, control characters or text-direction marks.",
  no_account: "This account no longer exists. Sign in again.",
} as const;

export async function createKeyAction(_previous: CreateKeyState, form: FormData): Promise<CreateKeyState> {
  const { id, email } = await viewer();
  if (!email && process.env.PAPYRUS_API_OPEN !== "1") {
    return { error: "Your GitHub account has no verified primary email, so it can't be matched to an invite." };
  }
  const made = await createKey(id, text(form, "name"), email);
  if ("error" in made) return { error: CREATE_ERRORS[made.error] };
  // The plan only: never the key, its name or the email.
  await trackServer("api_key_created", { plan: "free" });
  revalidatePath("/dashboard");
  return { key: made.key };
}

export async function revokeKeyAction(form: FormData): Promise<void> {
  const { id } = await viewer();
  await revokeKey(id, text(form, "keyId"));
  revalidatePath("/dashboard");
}

export type AccessRequestState = { ok?: boolean; error?: string };

const ACCESS_ERRORS = {
  email_invalid: "Enter an email address we can reply to.",
  pages_invalid: "Expected pages a month should be a whole number, or left empty.",
  note_too_long: "Keep the note under 2,000 characters.",
  already_requested: "We already have a request from you in the last day. We'll reply by email.",
  no_account: "This account no longer exists. Sign in again.",
} as const;

export async function requestAccessAction(_previous: AccessRequestState, form: FormData): Promise<AccessRequestState> {
  const { id } = await viewer();
  const pages = text(form, "monthlyPages").replace(/[\s,]/g, "");
  const monthlyPages = pages === "" ? null : /^\d+$/.test(pages) ? Number(pages) : NaN;
  const result = await requestAccess(id, text(form, "email"), monthlyPages, text(form, "note"));
  if ("error" in result) return { error: ACCESS_ERRORS[result.error] };
  revalidatePath("/dashboard");
  return { ok: true };
}

export type DeleteAccountState = { error?: string };

export async function deleteAccountAction(_previous: DeleteAccountState, form: FormData): Promise<DeleteAccountState> {
  const { id, email } = await viewer();
  if (text(form, "confirm").trim().toLowerCase() !== DELETE_PHRASE) {
    return { error: `Type “${DELETE_PHRASE}” to confirm.` };
  }
  await deleteAccount(id, email);
  await clearAccountHint();
  await signOut({ redirectTo: "/" });
  return {};
}

export async function signOutAction(): Promise<void> {
  await clearAccountHint();
  await signOut({ redirectTo: "/" });
}
