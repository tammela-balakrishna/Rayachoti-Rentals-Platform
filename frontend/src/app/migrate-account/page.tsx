import { redirect } from "next/navigation";

// Compatibility redirect for older bookmarks. No public migration form.
export default function MigrateAccount() {
  redirect("/login");
}
