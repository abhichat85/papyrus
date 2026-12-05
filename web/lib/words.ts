/** "a PDF", "an EPUB", "an HTML", "an Excel": the article goes by how the name is said. */
export function withArticle(label: string): string {
  return /^(?:[aeiou]|html\b)/i.test(label) ? `an ${label}` : `a ${label}`;
}
