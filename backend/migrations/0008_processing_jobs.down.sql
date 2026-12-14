-- 0008 down — remove processing jobs and their enum domains.
DROP TABLE IF EXISTS processing_jobs;
DROP TYPE IF EXISTS processing_job_status;
DROP TYPE IF EXISTS processing_job_type;
