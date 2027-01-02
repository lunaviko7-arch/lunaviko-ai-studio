# Creative trend and performance learning

LUNAVIKO combines two separate inputs:

1. **Public trend signals** — Google Trends India RSS and optional YouTube Data API most-popular metadata. These help spot broad topics and audience interests; they are not a complete view of every social platform.
2. **Our own video results** — a CSV/JSON export that the owner explicitly provides from YouTube Studio. The local analyser compares views, engagement and retention with creative labels to identify repeatable patterns.

## Use past video results

Export or manually prepare a CSV with one row per published video. Start from `performance_template.csv`. Useful fields:

- Metrics: `views`, `likes`, `comments`, `shares`, `impressions`, `average_view_duration_seconds`, `video_duration_seconds`, `stayed_to_watch_percent`, `average_percentage_viewed`, `subscribers_gained`.
- Creative labels: `hook_type`, `story_theme`, `pacing`, `visual_style`, `caption_style`.
- Optional identifiers: `video_id`, `title`, `published_at`.

Keep the export limited to video-level analytics. Do not include account credentials, private messages, viewer identities, email addresses or other personal information.

Run the pipeline with an explicitly supplied local export:

```bash
python studio/run_studio.py --idea "A tiny robot saves a lost star" --ai --trend-aware --performance-data /path/to/your_analytics.csv
```

The analyser writes `studio/output/performance_insights.json`; the AI story generator uses the bounded lessons to shape the next original story. If no export is supplied, performance learning is skipped. Trend-aware mode can still work independently.

## How the learning works

- Uses medians to reduce the influence of one unusually large result.
- Compares repeated creative labels only when at least two videos share the label.
- Uses available engagement and retention metrics, not views alone.
- Reports associations as hypotheses, not proof of causation.
- Warns when the sample is too small or retention data is missing.
- Encourages testing one or two improvements at a time rather than copying a viral video.

## Privacy and limits

- No automatic YouTube account connection, OAuth, channel login or upload.
- No phone/gallery/file scanning. The only analytics read are from the local path the owner explicitly passes to the command.
- No analytics are sent to trend providers. In AI mode, story generation currently uses the local Hugging Face model.
- Public trend collection may fail due to network/API availability; the pipeline should continue without it.
- Trend sources currently cover Google Trends India and optional YouTube Data API metadata, not every platform such as Instagram or TikTok.
- Performance data does not reveal why a viewer watched or left. Retention curves and audience context would improve future analysis.
