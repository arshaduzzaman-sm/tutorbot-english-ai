-- Switch the exam from PTE Academic to TOEFL iBT (2026 format). See docs/DECISIONS.md (2026-11-26).
-- TOEFL iBT has four sections: Reading, Listening, Writing, Speaking.
-- Section scores are 1-6 in half bands, so the learner's target is 1.0-6.0 in steps of 0.5.

create type public.exam_section as enum ('reading', 'listening', 'writing', 'speaking');

alter table public.question_categories
  alter column section type public.exam_section
  using (case section::text when 'speaking_writing' then 'writing' else section::text end)::public.exam_section;

drop type public.pte_section;

alter table public.profiles drop constraint if exists profiles_target_score_check;
alter table public.profiles
  alter column target_score type numeric(2, 1)
  using (case when target_score between 1 and 6 then target_score end);
alter table public.profiles
  add constraint profiles_target_score_check
  check (target_score between 1 and 6 and target_score * 2 = floor(target_score * 2));

comment on column public.profiles.target_score is 'TOEFL iBT target band, 1.0-6.0 in half bands.';
