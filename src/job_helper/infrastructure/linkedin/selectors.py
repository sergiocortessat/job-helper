"""Selectores CSS y scripts JavaScript de LinkedIn. Es el único fichero que los define.

Los scripts se ejecutan con `page.evaluate` y devuelven los dicts que lee `parsing.py`.
LinkedIn genera las clases CSS con nombres aleatorios (`hcbj5d`), así que los scripts se
apoyan solo en atributos estables (`componentkey`, `data-testid`, `aria-label`, `href`),
en los títulos visibles en inglés y en el orden de los párrafos.
"""

KEYWORDS_BOX = "input[placeholder='Describe the job you want']"

CARDS_SCRIPT = """
() => {
  const text = (node) => (node ? node.textContent.replace(/\\s+/g, ' ').trim() || null : null);
  const prefix = 'job-card-component-ref-';
  const nodes = document.querySelectorAll('div[role="button"][componentkey^="' + prefix + '"]');
  return Array.from(nodes).map((node) => {
    const paragraphs = Array.from(node.querySelectorAll('p')).filter((p) => !p.querySelector('p'));
    const titleNode = paragraphs[0];
    const visibleTitle = titleNode
      ? titleNode.querySelector(':scope > span[aria-hidden="true"]')
      : null;
    const dismiss = node.querySelector('button[aria-label^="Dismiss "][aria-label$=" job"]');
    const dismissTitle = dismiss
      ? dismiss.getAttribute('aria-label').replace(/^Dismiss /, '').replace(/ job$/, '').trim()
      : null;
    return {
      job_id: node.getAttribute('componentkey').slice(prefix.length) || null,
      title: text(visibleTitle) || dismissTitle || text(titleNode),
      company: text(paragraphs[1]),
      company_url: null,
      location: text(paragraphs[2]),
      workplace: null,
      flags: paragraphs.slice(3).map((p) => text(p)).filter(Boolean),
    };
  });
}
"""

DETAIL_SCRIPT = """
() => {
  const text = (node) => (node ? node.textContent.replace(/\\s+/g, ' ').trim() || null : null);
  const root = document.querySelector('main') || document.body;
  const heading = Array.from(root.querySelectorAll('h2')).find((h) => text(h) === 'About the job');
  let box = null;
  for (let node = heading; node && !box; node = node.parentElement) {
    box = node.querySelector('[data-testid="expandable-text-box"]');
  }
  const match = location.pathname.match(/\\/jobs\\/view\\/(?:[^/]*-)?(\\d+)/);
  const jobId = match ? match[1] : null;
  const insights = jobId
    ? Array.from(root.querySelectorAll('a[href*="/jobs/view/' + jobId + '"]'))
        .map((a) => text(a))
        .filter((value) => value && value.length <= 60)
    : [];
  const about = root.querySelector('[componentkey^="JobDetails_AboutTheCompany_"]');
  const companyFacts = about
    ? Array.from(about.querySelectorAll('p'))
        .filter((p) => !p.querySelector('[data-testid="expandable-text-box"]'))
        .map((p) => text(p))
        .filter((value) => value && value !== '•')
    : [];
  const meta = Array.from(root.querySelectorAll('p'))
    .map((p) => text(p))
    .filter((value) => value && value.includes('·') && /\\bago\\b/.test(value))
    .slice(0, 1);
  const link = (about && about.querySelector('a[href*="/company/"]'))
    || root.querySelector('a[href*="/company/"]');
  return {
    description: box ? box.innerText.trim() || null : null,
    insights: insights,
    company_facts: companyFacts,
    flags: meta.flatMap((value) => value.split('·').map((part) => part.trim()).filter(Boolean)),
    company_url: link ? link.href : null,
  };
}
"""

COMPANY_SCRIPT = """
() => {
  const root = document.querySelector('main');
  if (!root) return null;
  const labels = root.innerText
    .split('\\n')
    .map((line) => line.replace(/\\s+/g, ' ').trim())
    .filter((line) => line && line.length <= 120);
  return { labels: labels.slice(0, 400) };
}
"""
