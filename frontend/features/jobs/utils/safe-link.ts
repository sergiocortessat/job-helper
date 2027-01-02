/** Only web addresses are links: any other text of a source stays out of `href`. */
export function isWebLink(url: string): boolean {
  return /^https?:\/\//i.test(url);
}
