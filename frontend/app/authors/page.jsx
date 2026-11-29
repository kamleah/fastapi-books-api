/**
 * /authors page: the generic ResourceManager configured for authors.
 */
import ResourceManager from "@/components/resources/ResourceManager";

export const metadata = { title: "Authors" };

export default function AuthorsPage() {
  return <ResourceManager type="authors" />;
}
