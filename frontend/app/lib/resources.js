/**
 * Declarative config for the Books and Authors management pages.
 * Endpoints go through the Next.js proxy in app/api/backend/[...path].
 */
// One config object describes each admin page (fields, table columns, endpoint).
// ResourceManager renders ANY resource from this config - to add a new one (e.g.
// Publishers), add an entry here.
export const RESOURCES = {
  books: {
    slug: "books",
    title: "Books",
    singular: "book",
    description: "Search the catalogue, add new titles and keep prices and authors up to date.",
    // Browser URL. /api/backend/... is proxied by Next.js to FastAPI /api/v1/books
    // (see app/api/backend/[...path]/route.js).
    endpoint: "/api/backend/api/v1/books",
    editable: true,
    // Fields matched by the search box on the page.
    searchKeys: ["title", "isbn", "author_id"],
    fields: [
      { key: "title", label: "Title", required: true, maxLength: 200, placeholder: "The Pragmatic Programmer" },
      { key: "isbn", label: "ISBN", required: true, maxLength: 20, placeholder: "9780135957059" },
      { key: "price", label: "Price", type: "number", required: true, min: "0.01", step: "0.01", placeholder: "39.99" },
      { key: "author_id", label: "Author", type: "number", required: true, min: "1", step: "1", relation: "authors" },
    ],
    columns: [
      { key: "title", label: "Title", sortable: true, primary: true },
      { key: "author_id", label: "Author", sortable: true, kind: "author" },
      { key: "isbn", label: "ISBN", sortable: true, kind: "mono" },
      { key: "price", label: "Price", sortable: true, kind: "price", align: "right" },
    ],
  },
  authors: {
    slug: "authors",
    title: "Authors",
    singular: "author",
    description: "Keep the list of authors your books are linked to.",
    endpoint: "/api/backend/api/v1/authors",
    editable: true, // FastAPI exposes PATCH /api/v1/authors/{author_id}.
    searchKeys: ["name", "email"],
    fields: [
      { key: "name", label: "Full name", required: true, minLength: 5, maxLength: 100, placeholder: "Robert C. Martin" },
      { key: "email", label: "Email", type: "email", required: true, placeholder: "author@example.com" },
    ],
    columns: [
      { key: "name", label: "Name", sortable: true, primary: true, kind: "person" },
      { key: "email", label: "Email", sortable: true },
    ],
  },
};

// Options shown in the 'rows per page' dropdown.
export const PAGE_SIZES = [5, 10, 20, 50];

/** Rotating accent colours used for book spines and author avatars. */
export const SWATCHES = ["bg-brand", "bg-azure", "bg-ochre", "bg-plum"];

// Pick a stable colour from the list for an id, so the same book/author always gets
// the same colour.
export function swatchFor(id) {
  const n = Number(id);
  return SWATCHES[(Number.isFinite(n) ? Math.abs(n) : 0) % SWATCHES.length];
}
