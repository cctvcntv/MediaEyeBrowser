function isContentUrl(u) {
  return /^https?:\/\/\S+\/(video|note|article|explore|p|question|answer|status|watch|short-video|detail)\b/i.test(u || '');
}
const urls=['https://www.douyin.com/video/7681319033807510208','https://www.toutiao.com/article/7705039340971295266/','https://www.douyin.com/jingxuan','', 'https://weibo.com/123/ABC'];
urls.forEach(u=>console.log(JSON.stringify(u), '->', isContentUrl(u)));
