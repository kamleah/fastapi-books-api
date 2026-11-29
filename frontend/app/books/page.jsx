/**
 * /books page: the generic ResourceManager configured for books.
 */
import ResourceManager from "@/components/resources/ResourceManager";

export const metadata = { title: "Books" };

export default function BooksPage() {
  return <ResourceManager type="books" />;
}
