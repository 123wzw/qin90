from fastapi import APIRouter, HTTPException
import logging
from typing import List

from src.models import AnalysisTask, AnalysisTaskStatus
from src.services.analysis_service import analysis_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tasks", tags=["Analysis Tasks"])


@router.get("", response_model=List[AnalysisTask])
async def get_all_tasks(
    status: AnalysisTaskStatus = None,
    task_type: str = None
):
    tasks = analysis_service.get_all_tasks()
    
    if status:
        tasks = [t for t in tasks if t.status == status]
    
    if task_type:
        tasks = [t for t in tasks if t.type == task_type]
    
    return tasks


@router.get("/{task_id}", response_model=AnalysisTask)
async def get_task(task_id: str):
    task = analysis_service.get_task(task_id)
    
    if not task:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found"
        )
    
    return task


@router.delete("/{task_id}")
async def delete_task(task_id: str):
    task = analysis_service.get_task(task_id)
    
    if not task:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found"
        )
    
    del analysis_service.tasks[task_id]
    
    return {"message": f"Task {task_id} deleted successfully"}
