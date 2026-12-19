-- Optional in-browser transcription (SPEC 6.3): the learner's device runs Whisper and sends only the transcript
-- and word timings. No audio is stored for these answers. The worker reads the timings from this column.
alter table public.evaluations
  add column client_words jsonb
    check (client_words is null or (jsonb_typeof(client_words) = 'array' and jsonb_array_length(client_words) <= 1500));

comment on column public.evaluations.client_words is
  'Word timings [{word,start,end}] from in-browser transcription; null when the API transcribed the audio.';
