# Planet Multiverse Poster

Posts approved Planet Multiverse news stories to the Facebook Page, Instagram (carousel) and X — free, using each platform's own API and GitHub Actions.

## How it works

1. Claude finds a story, builds the cards and captions, and sends a draft for approval.
2. Once approved, Claude adds a folder to `posts/approved/<date-slug>/` with the images and a `post.json`.
3. The **Post approved stories** action runs, posts to each platform, and writes `posted.json` in that folder so the story is never posted twice. If one platform fails, the others still post, and the next run retries only the one that failed.

### post.json

```json
{
  "x_text": "X post text",
  "fb_text": "Facebook caption",
  "ig_caption": "Instagram caption",
  "x_image": "card.png",
  "fb_image": "card.png",
  "ig_images": ["slide1.png", "slide2.png", "slide3.png", "slide4.png"]
}
```

Leave out a platform's fields to skip that platform.

## Secrets (Settings → Secrets and variables → Actions)

| Secret | Where it comes from |
|---|---|
| `FB_PAGE_TOKEN` | Long-lived Page access token from the Meta developer app |
| `FB_PAGE_ID` | Planet Multiverse Facebook Page ID |
| `IG_USER_ID` | Instagram professional account ID linked to that Page |
| `X_API_KEY`, `X_API_SECRET` | X developer app → Keys and tokens → Consumer keys |
| `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` | X developer app → Access token and secret (Read and Write) for @PlntMultiverse |

Keys go only into these secrets — never into a file in this repo, since the repo is public.
