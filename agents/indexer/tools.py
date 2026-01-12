"""Job management for indexing operations."""

import logging
from typing import Dict, Optional
from uuid import UUID

from shared.models import IndexingJob, JobStatus

logger = logging.getLogger(__name__)


class IndexingJobManager:
    """Manages indexing jobs."""
    
    def __init__(self) -> None:
        """Initialize the job manager."""
        self.jobs: Dict[str, IndexingJob] = {}
    
    def add_job(self, job: IndexingJob) -> None:
        """Add a new job.
        
        Args:
            job: Indexing job to add
        """
        self.jobs[str(job.job_id)] = job
        logger.info("Added indexing job %s", job.job_id)
    
    def get_job(self, job_id: str) -> Optional[IndexingJob]:
        """Get a job by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            IndexingJob or None if not found
        """
        return self.jobs.get(job_id)
    
    def update_job(self, job: IndexingJob) -> None:
        """Update a job.
        
        Args:
            job: Updated job
        """
        self.jobs[str(job.job_id)] = job
    
    def delete_job(self, job_id: str) -> None:
        """Delete a job.
        
        Args:
            job_id: Job identifier
        """
        if job_id in self.jobs:
            del self.jobs[job_id]
            logger.info("Deleted indexing job %s", job_id)
    
    def list_jobs(self) -> list[IndexingJob]:
        """List all jobs.
        
        Returns:
            List of all jobs
        """
        return list(self.jobs.values())
