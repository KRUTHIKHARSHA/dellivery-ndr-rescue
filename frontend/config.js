// Keep local development and the API's own static pages on the same origin.
window.RESCUE_API = location.origin === 'https://dellivery-ndr-rescue-tan.vercel.app'
  ? 'https://rescue-api-production.up.railway.app'
  : '';
