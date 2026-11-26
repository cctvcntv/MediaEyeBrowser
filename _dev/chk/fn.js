function isContentUrl(u) {
  return /^https?:\/\/\S+\/(video|note|article|explore|p|question|answer|status|watch|short-video|detail)\b/i.test(u || '');
}