/**
 * Utility formatters for French relative dates, numbers, and user initials.
 */

export function getUserInitials(username) {
  if (!username || typeof username !== 'string') return '?';
  const parts = username.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function formatRelativeTimeFr(secondsAgo) {
  if (secondsAgo === null || secondsAgo === undefined) return '';
  if (secondsAgo < 60) return "À l'instant";
  const minutes = Math.floor(secondsAgo / 60);
  if (minutes < 60) return `Il y a ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `Il y a ${hours} h`;
  const days = Math.floor(hours / 24);
  return `Il y a ${days} j`;
}

export function formatDateFr(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('fr-FR', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatActivityLabelFr(event) {
  const title = event.survey_title || `Sondage #${event.survey_id}`;
  switch (event.type) {
    case 'survey_published':
      return `Sondage publié : ${title}`;
    case 'survey_closed':
      return `Sondage clôturé : ${title}`;
    case 'response_received':
      return `Nouvelle réponse reçue : ${title}`;
    case 'decision_passport_generated':
      return `Passeport de décision généré : ${title}`;
    default:
      return title;
  }
}

export function formatConsensusClassificationFr(classification) {
  switch (classification) {
    case 'high':
      return 'Bon consensus';
    case 'moderate':
      return 'Consensus modéré';
    case 'low':
      return 'Faible consensus';
    default:
      return 'Données insuffisantes';
  }
}

export function formatSurveyStatusFr(status) {
  switch (status) {
    case 'published':
      return 'Publié';
    case 'closed':
      return 'Clôturé';
    case 'draft':
    default:
      return 'Brouillon';
  }
}

export function getParticipationTokenKey(surveyId) {
  return `polaris_participation_token_${surveyId}`;
}
