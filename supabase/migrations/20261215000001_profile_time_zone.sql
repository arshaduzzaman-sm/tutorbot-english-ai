-- The learner's time zone (IANA name such as Asia/Dhaka), so streaks, "today" and daily charts follow their own
-- calendar day instead of UTC. Set automatically from the browser; the API checks the name before saving.
alter table public.profiles
  add column time_zone text not null default 'UTC' check (char_length(time_zone) between 1 and 64);
