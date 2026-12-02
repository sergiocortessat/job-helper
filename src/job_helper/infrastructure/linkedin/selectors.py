"""Selectores CSS y scripts JavaScript de LinkedIn. Es el único fichero que los define.

Los scripts se ejecutan con `page.evaluate` y devuelven los dicts que lee `parsing.py`.
"""

KEYWORDS_BOX = "input[aria-label='Search by title, skill, or company']"
LOCATION_BOX = "input[aria-label='City, state, or zip code']"
RESULTS_LIST = "ul.jobs-search__results-list, div.jobs-search-results-list"

CARDS_SCRIPT = """
() => {
  const text = (node) => (node ? node.textContent.replace(/\\s+/g, ' ').trim() || null : null);
  const nodes = document.querySelectorAll(
    'div.job-card-container[data-job-id], li[data-occludable-job-id], ' +
    'ul.jobs-search__results-list > li'
  );
  return Array.from(nodes).map((node) => {
    const holder = node.matches('[data-job-id]') ? node : node.querySelector('[data-job-id]');
    const jobId =
      (holder && holder.getAttribute('data-job-id')) ||
      node.getAttribute('data-occludable-job-id') ||
      null;
    const company = node.querySelector(
      '.artdeco-entity-lockup__subtitle, .job-card-container__primary-description, ' +
      '.base-search-card__subtitle'
    );
    const link = node.querySelector('a[href*="/company/"]');
    return {
      job_id: jobId,
      title: text(node.querySelector(
        '.job-card-list__title, .base-search-card__title, a.job-card-container__link'
      )),
      company: text(company),
      company_url: link ? link.href : null,
      location: text(node.querySelector(
        '.job-card-container__metadata-item, .job-search-card__location'
      )),
      workplace: null,
      flags: Array.from(node.querySelectorAll(
        '.job-card-container__footer-item, .job-card-list__footer-wrapper li'
      )).map((item) => text(item)).filter(Boolean),
    };
  });
}
"""

DETAIL_SCRIPT = """
() => {
  const text = (node) => (node ? node.textContent.replace(/\\s+/g, ' ').trim() || null : null);
  const criteria = {};
  document.querySelectorAll(
    '.description__job-criteria-item, .job-details-jobs-unified-top-card__job-insight'
  ).forEach((item) => {
    const label = text(item.querySelector('h3, .description__job-criteria-subheader'));
    const value = text(item.querySelector('span, .description__job-criteria-text'));
    if (label && value) criteria[label] = value;
  });
  const link = document.querySelector(
    '.job-details-jobs-unified-top-card__company-name a, a.topcard__org-name-link'
  );
  const salary = document.querySelector(
    '.job-details-fit-level-preferences button, .compensation__salary'
  );
  return {
    description: text(document.querySelector(
      '#job-details, .jobs-description__content, .show-more-less-html__markup'
    )),
    criteria: criteria,
    salary: text(salary),
    flags: Array.from(document.querySelectorAll(
      '.job-details-jobs-unified-top-card__tertiary-description-container span, ' +
      '.posted-time-ago__text'
    )).map((item) => text(item)).filter(Boolean),
    company_url: link ? link.href : null,
  };
}
"""

COMPANY_SCRIPT = """
() => {
  const text = (node) => (node ? node.textContent.replace(/\\s+/g, ' ').trim() || null : null);
  const about = document.querySelector(
    'section.org-about-module, section.org-page-details-module__card-spacing, ' +
    'div.org-grid__content-height-enforcer'
  );
  if (!about) return null;
  const labels = Array.from(about.querySelectorAll('dt, dd, li, span'))
    .map((node) => text(node))
    .filter(Boolean);
  const header = document.querySelector('.org-top-card, .top-card-layout');
  if (header) {
    header.querySelectorAll('span, li, div').forEach((node) => {
      const value = text(node);
      if (value && value.length < 80) labels.push(value);
    });
  }
  return { labels: labels };
}
"""
