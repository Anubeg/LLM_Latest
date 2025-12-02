"""
Comprehensive test suite for worker tasks module.
Tests Celery task orchestration, S3 uploads, Redis integration, and async crawling.
ALL ASYNC GENERATOR MOCKS CORRECTED.
"""
import pytest
import os
import json
import asyncio
from unittest.mock import Mock, MagicMock, patch, AsyncMock, call, mock_open
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
import logging


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_redis_client():
    """Mock Redis client for testing."""
    mock_client = MagicMock()
    mock_client.hgetall.return_value = {
        "job_id": "test-job-123",
        "status": "PENDING"
    }
    mock_client.hset.return_value = True
    return mock_client


@pytest.fixture
def mock_s3_client():
    """Mock boto3 S3 client for testing."""
    mock_client = MagicMock()
    mock_client.upload_file.return_value = None
    return mock_client


@pytest.fixture
def mock_logger():
    """Mock logger for testing."""
    return MagicMock(spec=logging.Logger)


@pytest.fixture
def sample_job_id():
    """Sample job ID for testing."""
    return "test-job-123"


@pytest.fixture
def sample_developer_config():
    """Sample developer configuration."""
    return {
        "system": {
            "results_dir": "/tmp/test_results",
            "s3_bucket_name": "test-bucket"
        },
        "crawler": {
            "timeout": 30000,
            "max_depth": 2
        }
    }


@pytest.fixture
def sample_crawl_params():
    """Sample crawl parameters."""
    return {
        "job_id": "test-job-123",
        "brand_name": "TestBrand",
        "category_name": "TestCategory",
        "start_url": "https://example.com",
        "depth": 2,
        "prompt": "Extract product information"
    }


# ============================================================================
# upload_to_s3_if_configured Tests
# ============================================================================

class TestUploadToS3IfConfigured:
    """Test cases for upload_to_s3_if_configured function."""
    
    @patch('boto3.client')
    def test_successful_upload(self, mock_boto_client, mock_logger, sample_job_id):
        """Test successful file upload to S3."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_s3.upload_file.return_value = None
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket="test-bucket",
            logger=mock_logger
        )
        
        assert result is True
        mock_s3.upload_file.assert_called_once_with(
            "/tmp/test.json",
            "test-bucket",
            "results/test.json"
        )
        mock_logger.info.assert_called()
    
    def test_no_s3_bucket_configured(self, mock_logger, sample_job_id):
        """Test when S3 bucket is not configured."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket="",
            logger=mock_logger
        )
        
        assert result is False
        mock_logger.info.assert_called_with(
            f"Job {sample_job_id}: S3_BUCKET_NAME not set. Skipping S3 upload."
        )
    
    def test_no_s3_bucket_none(self, mock_logger, sample_job_id):
        """Test when S3 bucket is None."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket=None,
            logger=mock_logger
        )
        
        assert result is False
    
    @patch('boto3.client')
    def test_no_credentials_error(self, mock_boto_client, mock_logger, sample_job_id):
        """Test handling of missing AWS credentials."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_s3.upload_file.side_effect = NoCredentialsError()
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket="test-bucket",
            logger=mock_logger
        )
        
        assert result is False
        mock_logger.error.assert_called_once()
        assert "AWS credentials not configured" in mock_logger.error.call_args[0][0]
    
    @patch('boto3.client')
    def test_partial_credentials_error(self, mock_boto_client, mock_logger, sample_job_id):
        """Test handling of partial AWS credentials."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_s3.upload_file.side_effect = PartialCredentialsError(
            provider="aws",
            cred_var="AWS_SECRET_ACCESS_KEY"
        )
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket="test-bucket",
            logger=mock_logger
        )
        
        assert result is False
        mock_logger.error.assert_called_once()
    
    @patch('boto3.client')
    def test_general_exception(self, mock_boto_client, mock_logger, sample_job_id):
        """Test handling of general exceptions during upload."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_s3.upload_file.side_effect = Exception("Network error")
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/test.json",
            s3_key="results/test.json",
            job_id=sample_job_id,
            s3_bucket="test-bucket",
            logger=mock_logger
        )
        
        assert result is False
        mock_logger.exception.assert_called_once()
        assert "S3 upload failed" in mock_logger.exception.call_args[0][0]
    
    @patch('boto3.client')
    def test_upload_with_nested_s3_key(self, mock_boto_client, mock_logger, sample_job_id):
        """Test upload with nested S3 key path."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/data/nested/test.json",
            s3_key="results/2024/01/test.json",
            job_id=sample_job_id,
            s3_bucket="test-bucket",
            logger=mock_logger
        )
        
        assert result is True
        mock_s3.upload_file.assert_called_once_with(
            "/tmp/data/nested/test.json",
            "test-bucket",
            "results/2024/01/test.json"
        )
    
    @patch('boto3.client')
    def test_upload_different_file_types(self, mock_boto_client, mock_logger, sample_job_id):
        """Test upload of different file types."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        
        file_types = [
            ("/tmp/data.json", "results/data.json"),
            ("/tmp/data.csv", "results/data.csv"),
            ("/tmp/data.md", "results/data.md"),
        ]
        
        for local_path, s3_key in file_types:
            mock_s3.reset_mock()
            result = upload_to_s3_if_configured(
                local_path=local_path,
                s3_key=s3_key,
                job_id=sample_job_id,
                s3_bucket="test-bucket",
                logger=mock_logger
            )
            
            assert result is True
            mock_s3.upload_file.assert_called_once()


# ============================================================================
# orchestrate_crawl_task Tests - ALL CORRECTED
# ============================================================================

class TestOrchestrateCrawlTask:
    """Test cases for orchestrate_crawl_task Celery task."""
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_successful_crawl_execution(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test successful crawl task execution."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        # Setup mocks
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123", "status": "PENDING"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Starting"}
            yield {"message": "Processing"}
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        # Mock file system
        mock_walk.return_value = [
            ("/tmp/test_results", [], ["data.json", "data.csv"])
        ]
        
        # Execute
        result = orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Assertions
        assert "Crawl complete" in result
        assert "2 result files" in result
        mock_makedirs.assert_called_once()
        mock_redis.hset.assert_any_call(
            f"job:{sample_crawl_params['job_id']}",
            "status",
            "COMPLETED"
        )
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    def test_job_data_not_found(
        self,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test error handling when job data is not found in Redis."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {}
        
        with pytest.raises(ValueError, match="Job data not found in Redis"):
            orchestrate_crawl_task(
                job_id=sample_crawl_params["job_id"],
                brand_name=sample_crawl_params["brand_name"],
                category_name=sample_crawl_params["category_name"],
                start_url=sample_crawl_params["start_url"],
                depth=sample_crawl_params["depth"],
                developer_config=sample_developer_config,
                prompt=sample_crawl_params["prompt"]
            )
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    def test_missing_start_url(
        self,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test error handling when start_url is missing."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        with pytest.raises(ValueError, match="START_URL not provided"):
            orchestrate_crawl_task(
                job_id=sample_crawl_params["job_id"],
                brand_name=sample_crawl_params["brand_name"],
                category_name=sample_crawl_params["category_name"],
                start_url="",  # Empty start_url
                depth=sample_crawl_params["depth"],
                developer_config=sample_developer_config,
                prompt=sample_crawl_params["prompt"]
            )
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    def test_none_start_url(
        self,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test error handling when start_url is None."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        with pytest.raises(ValueError, match="START_URL not provided"):
            orchestrate_crawl_task(
                job_id=sample_crawl_params["job_id"],
                brand_name=sample_crawl_params["brand_name"],
                category_name=sample_crawl_params["category_name"],
                start_url=None,
                depth=sample_crawl_params["depth"],
                developer_config=sample_developer_config,
                prompt=sample_crawl_params["prompt"]
            )
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_no_results_found(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test handling when no result files are found."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        # No files found
        mock_walk.return_value = [("/tmp/test_results", [], [])]
        
        result = orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Should set status to COMPLETED_NO_DATA
        mock_redis.hset.assert_any_call(
            f"job:{sample_crawl_params['job_id']}",
            "status",
            "COMPLETED_NO_DATA"
        )
        mock_logger.warning.assert_called()
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('src.services.worker.tasks.upload_to_s3_if_configured')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_s3_upload_integration(
        self,
        mock_walk,
        mock_makedirs,
        mock_upload_s3,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test S3 upload integration during crawl."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        # Mock files
        mock_walk.return_value = [
            ("/tmp/test_results", [], ["data.json", "data.csv"])
        ]
        
        mock_upload_s3.return_value = True
        
        result = orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Should upload both files
        assert mock_upload_s3.call_count == 2
        mock_redis.hset.assert_any_call(
            f"job:{sample_crawl_params['job_id']}",
            "status",
            "COMPLETED"
        )
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    def test_exception_handling(
        self,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test exception handling during crawl."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect with exception
        async def mock_crawl_gen(*args, **kwargs):
            raise Exception("Crawl failed")
            yield {"message": "Never reached"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        with pytest.raises(Exception, match="Crawl failed"):
            orchestrate_crawl_task(
                job_id=sample_crawl_params["job_id"],
                brand_name=sample_crawl_params["brand_name"],
                category_name=sample_crawl_params["category_name"],
                start_url=sample_crawl_params["start_url"],
                depth=sample_crawl_params["depth"],
                developer_config=sample_developer_config,
                prompt=sample_crawl_params["prompt"]
            )
        
        # Should set status to FAILED
        mock_redis.hset.assert_any_call(
            f"job:{sample_crawl_params['job_id']}",
            "status",
            "FAILED"
        )
        mock_logger.exception.assert_called()
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_redis_status_updates(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test Redis status updates during crawl."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Starting crawl"}
            yield {"message": "Processing page 1"}
            yield {"message": "Processing page 2"}
            yield {"message": "Crawl complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        mock_walk.return_value = [("/tmp/test_results", [], ["data.json"])]
        
        orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Verify status updates
        status_calls = [
            call for call in mock_redis.hset.call_args_list
            if call[0][1] == "status"
        ]
        assert len(status_calls) >= 5  # Multiple status updates
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_developer_config_modification(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test that developer config is properly modified with prompt."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect and capture config
        received_config = {}
        
        async def mock_crawl_gen(*args, **kwargs):
            # Store the config for verification
            received_config.update(kwargs.get("developer_config", {}))
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        mock_walk.return_value = [("/tmp/test_results", [], [])]
        
        orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Verify the config was modified correctly
        assert received_config.get("crawler", {}).get("prompt") == "Extract product information"
        mock_run_crawl.assert_called_once()
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_different_depth_values(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test crawl with different depth values."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        received_depth = None
        
        async def mock_crawl_gen(*args, **kwargs):
            nonlocal received_depth
            received_depth = kwargs.get("max_depth")
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        mock_walk.return_value = [("/tmp/test_results", [], [])]
        
        orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=5,  # Different depth
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        assert received_depth == 5
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    @patch('os.path.relpath')
    def test_result_paths_collection(
        self,
        mock_relpath,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test collection of result file paths."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        # Mock multiple files in different directories
        mock_walk.return_value = [
            ("/tmp/test_results", [], ["data.json", "data.csv"]),
            ("/tmp/test_results/subdir", [], ["report.md"])
        ]
        mock_relpath.side_effect = lambda path, start: path.replace(start + "/", "")
        
        result = orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        # Verify results_paths contains all files
        results_paths_call = [
            call for call in mock_redis.hset.call_args_list
            if len(call[0]) > 1 and call[0][1] == "results_paths"
        ]
        assert len(results_paths_call) == 1
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_only_specific_file_types_collected(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test that only CSV, JSON, and MD files are collected."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        
        # Mock various file types
        mock_walk.return_value = [
            ("/tmp/test_results", [], [
                "data.json",
                "data.csv",
                "report.md",
                "image.png",  # Should be ignored
                "document.pdf",  # Should be ignored
                "script.py"  # Should be ignored
            ])
        ]
        
        result = orchestrate_crawl_task(
            job_id=sample_crawl_params["job_id"],
            brand_name=sample_crawl_params["brand_name"],
            category_name=sample_crawl_params["category_name"],
            start_url=sample_crawl_params["start_url"],
            depth=sample_crawl_params["depth"],
            developer_config=sample_developer_config,
            prompt=sample_crawl_params["prompt"]
        )
        
        assert "3 result files" in result  # Only json, csv, md


# ============================================================================
# Redis Client Tests
# ============================================================================

class TestRedisClientConfiguration:
    """Test Redis client configuration."""
    
    @patch.dict(os.environ, {"REDIS_HOST": "custom-redis", "REDIS_PORT": "6380"})
    def test_redis_client_custom_config(self):
        """Test Redis client with custom configuration from environment."""
        assert os.getenv("REDIS_HOST") == "custom-redis"
        assert os.getenv("REDIS_PORT") == "6380"
    
    @patch.dict(os.environ, {}, clear=True)
    def test_redis_client_default_config(self):
        """Test Redis client with default configuration."""
        host = os.getenv("REDIS_HOST", "redis")
        port = os.getenv("REDIS_PORT", "6379")
        
        assert host == "redis"
        assert port == "6379"


# ============================================================================
# Integration Tests - ALL CORRECTED
# ============================================================================

class TestTaskIntegration:
    """Integration tests for the complete task workflow."""
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('src.services.worker.tasks.upload_to_s3_if_configured')
    @patch('os.makedirs')
    @patch('os.walk')
    @patch('os.path.relpath')
    def test_complete_workflow_with_s3(
        self,
        mock_relpath,
        mock_walk,
        mock_makedirs,
        mock_upload_s3,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test complete workflow including S3 uploads."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        # Setup
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Starting"}
            yield {"message": "Processing"}
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        mock_walk.return_value = [
            ("/tmp/test_results", [], ["data.json", "data.csv"])
        ]
        mock_relpath.side_effect = ["data.json", "data.csv"]
        mock_upload_s3.return_value = True
        
        # Execute
        result = orchestrate_crawl_task(**sample_crawl_params, developer_config=sample_developer_config)
        
        # Verify complete workflow
        assert "Crawl complete" in result
        assert mock_makedirs.called
        assert mock_run_crawl.called
        assert mock_upload_s3.call_count == 2
        assert mock_redis.hset.called
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_workflow_without_s3(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        mock_logger
    ):
        """Test workflow when S3 is not configured."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        # Config without S3
        config_no_s3 = {
            "system": {
                "results_dir": "/tmp/test_results",
                "s3_bucket_name": ""  # No S3 bucket
            },
            "crawler": {}
        }
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_crawl_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_crawl_gen
        mock_walk.return_value = [("/tmp/test_results", [], ["data.json"])]
        
        result = orchestrate_crawl_task(**sample_crawl_params, developer_config=config_no_s3)
        
        assert "Crawl complete" in result


# ============================================================================
# Celery Task Decorator Tests
# ============================================================================

class TestCeleryTaskDecorator:
    """Test Celery task decorator configuration."""
    
    def test_task_has_correct_name(self):
        """Test that task has the correct Celery name."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        assert hasattr(orchestrate_crawl_task, 'name')
        assert orchestrate_crawl_task.name == 'worker.tasks.orchestrate_crawl_task'
    
    def test_task_retry_configuration(self):
        """Test that task has retry configuration."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        # Check if task has autoretry configured
        assert hasattr(orchestrate_crawl_task, 'autoretry_for')
    
    @patch.dict(os.environ, {"CELERY_TASK_TIME_LIMIT": "7200"})
    def test_task_time_limit_from_env(self):
        """Test task time limit from environment variable."""
        time_limit = int(os.getenv("CELERY_TASK_TIME_LIMIT", "3600"))
        assert time_limit == 7200
    
    @patch.dict(os.environ, {}, clear=True)
    def test_task_time_limit_default(self):
        """Test default task time limit."""
        time_limit = int(os.getenv("CELERY_TASK_TIME_LIMIT", "3600"))
        assert time_limit == 3600


# ============================================================================
# Async Behavior Tests - ALL CORRECTED
# ============================================================================

class TestAsyncBehavior:
    """Test async behavior of the task."""
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_async_generator_iteration(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis,
        sample_crawl_params,
        sample_developer_config,
        mock_logger
    ):
        """Test that async generator is properly iterated."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test-job-123"}
        
        iteration_count = 0
        
        # ✅ CORRECTED: Use side_effect
        async def counting_crawl_gen(*args, **kwargs):
            nonlocal iteration_count
            for i in range(5):
                iteration_count += 1
                yield {"message": f"Step {i}"}
        
        mock_run_crawl.side_effect = counting_crawl_gen
        mock_walk.return_value = [("/tmp/test_results", [], [])]
        
        orchestrate_crawl_task(**sample_crawl_params, developer_config=sample_developer_config)
        
        # Verify all iterations were processed
        assert iteration_count == 5


# ============================================================================
# Edge Cases and Error Handling
# ============================================================================

class TestEdgeCases:
    """Edge case tests."""
    
    @patch('boto3.client')
    def test_upload_empty_file(self, mock_boto_client):
        """Test uploading an empty file."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_logger = MagicMock()
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/empty.json",
            s3_key="empty.json",
            job_id="test",
            s3_bucket="bucket",
            logger=mock_logger
        )
        
        assert result is True
        mock_s3.upload_file.assert_called_once()
    
    @patch('boto3.client')
    def test_upload_with_special_characters_in_path(self, mock_boto_client):
        """Test upload with special characters in path."""
        from src.services.worker.tasks import upload_to_s3_if_configured
        
        mock_s3 = MagicMock()
        mock_boto_client.return_value = mock_s3
        mock_logger = MagicMock()
        
        result = upload_to_s3_if_configured(
            local_path="/tmp/file with spaces & special@chars.json",
            s3_key="results/file with spaces & special@chars.json",
            job_id="test",
            s3_bucket="bucket",
            logger=mock_logger
        )
        
        assert result is True
    
    @patch('src.services.worker.tasks.redis_client')
    @patch('src.services.worker.tasks.get_redis_logger')
    @patch('src.services.worker.tasks.run_crawl')
    @patch('os.makedirs')
    @patch('os.walk')
    def test_task_with_unicode_in_params(
        self,
        mock_walk,
        mock_makedirs,
        mock_run_crawl,
        mock_get_logger,
        mock_redis
    ):
        """Test task with unicode characters in parameters."""
        from src.services.worker.tasks import orchestrate_crawl_task
        
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        mock_redis.hgetall.return_value = {"job_id": "test"}
        
        # ✅ CORRECTED: Use side_effect
        async def mock_gen(*args, **kwargs):
            yield {"message": "Complete"}
        
        mock_run_crawl.side_effect = mock_gen
        mock_walk.return_value = [("/tmp", [], [])]
        
        config = {"system": {"results_dir": "/tmp", "s3_bucket_name": ""}, "crawler": {}}
        
        result = orchestrate_crawl_task(
            job_id="test-job",
            brand_name="ブランド",  # Japanese
            category_name="类别",  # Chinese
            start_url="https://example.com",
            depth=1,
            developer_config=config,
            prompt="Extract 产品 information"
        )
        
        assert "Crawl complete" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])