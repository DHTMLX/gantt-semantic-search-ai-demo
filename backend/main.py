import fastapi
import fastapi.middleware.cors
import html
import json
import logging
import ollama
import pydantic
import uvicorn

TaskId = str | int
LinkId = str | int

class ModelTaskAPI(pydantic.BaseModel):
    id: TaskId
    text: str
    description: str
    parent: TaskId
    progress: float
    duration: int
    start_date: str
    end_date: str

class ModelLinkAPI(pydantic.BaseModel):
    id: LinkId
    source: TaskId
    target: TaskId
    type: str

class SearchRequest(pydantic.BaseModel):
    query: str

class SearchResult(pydantic.BaseModel):
    id: TaskId
    score: float



class Application:

    MODEL_NAME = "all-minilm"
    SIMILARITY_THRESHOLD = 0.4

    @staticmethod
    def sanitize_task(task: ModelTaskAPI) -> ModelTaskAPI:
        return task.model_copy(update = {
            "text": html.escape(task.text),
            "description": html.escape(task.description),
        })

    @staticmethod
    def get_indexable_text(task: ModelTaskAPI) -> str:
        return f"{task.text}\n{task.description}"

    @staticmethod
    def get_embedding(text: str) -> list[float]:
        response = ollama.embed(
            model = Application.MODEL_NAME,
            input = text,
            truncate = True
        )
        return response.embeddings[0]

    def __init__(self):

        with open("data.json", "r", encoding = "utf-8") as file:

            data = json.load(file)
            self.document_storage: dict[TaskId, ModelTaskAPI] = {
                record["id"] : ModelTaskAPI(
                    id = record["id"],
                    text = record["text"],
                    description = record["description"],
                    parent = record["parent"],
                    progress = record["progress"],
                    duration = record["duration"],
                    start_date = record["start_date"],
                    end_date = record["end_date"]
                )
                for record in data["document_storage"].values()
            }
            self.link_storage: dict[LinkId, ModelLinkAPI] = {
                record["id"] : ModelLinkAPI(
                    id = record["id"],
                    source = record["source"],
                    target = record["target"],
                    type = record["type"]
                )
                for record in data["link_storage"].values()
            }
            self.vector_storage: dict[TaskId, list[float]] = {
                data["document_storage"][id]["id"] : record
                for id, record in data["vector_storage"].items()
            }

        self.application = fastapi.FastAPI()
        self.application.add_middleware(
            fastapi.middleware.cors.CORSMiddleware,
            allow_origins = ["*"],
            allow_credentials = True,
            allow_methods = ["*"],
            allow_headers = ["*"],
        )

        @self.application.get("/api/read")
        async def read():

            try:

                return fastapi.responses.JSONResponse(
                    content = fastapi.encoders.jsonable_encoder({
                        "tasks": [
                            {**document.model_dump(), "open": True}
                            for _, document in self.document_storage.items()
                        ],
                        "links": [
                            {**link.model_dump()}
                            for _, link in self.link_storage.items()
                        ]
                    })
                )

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/tasks/create")
        async def tasks_create(request: ModelTaskAPI):

            try:

                request = Application.sanitize_task(request)
                embedding = Application.get_embedding(Application.get_indexable_text(request))

                self.document_storage[request.id] = request
                self.vector_storage[request.id] = embedding

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "created",
                        "tid": request.id
                    }
                )

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/tasks/update")
        async def tasks_update(request: ModelTaskAPI):

            try:

                if request.id not in self.document_storage:
                    raise fastapi.HTTPException(status_code = 404, detail = f"Task '{request.id}' not found")

                request = Application.sanitize_task(request)
                embedding = Application.get_embedding(Application.get_indexable_text(request))

                self.document_storage[request.id] = request
                self.vector_storage[request.id] = embedding

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "updated"
                    }
                )

            except fastapi.HTTPException:
                raise

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/tasks/delete")
        async def tasks_delete(request: ModelTaskAPI):

            try:

                if request.id not in self.document_storage:
                    raise fastapi.HTTPException(status_code = 404, detail = f"Task '{request.id}' not found")

                del self.document_storage[request.id]
                del self.vector_storage[request.id]

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "deleted"
                    }
                )
            
            except fastapi.HTTPException:
                raise

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/links/create")
        async def links_create(request: ModelLinkAPI):

            try:

                self.link_storage[request.id] = request
     
                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "created", 
                        "tid": request.id
                    }
                )

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/links/update")
        async def links_update(request: ModelLinkAPI):

            try:

                if request.id not in self.link_storage:
                    raise fastapi.HTTPException(status_code = 404, detail = f"Link '{request.id}' not found")

                self.link_storage[request.id] = request

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "updated"
                    }
                )

            except fastapi.HTTPException:
                raise

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post("/api/links/delete")
        async def links_delete(request: ModelLinkAPI):

            try:

                if request.id not in self.link_storage:
                    raise fastapi.HTTPException(status_code = 404, detail = f"Link '{request.id}' not found")

                del self.link_storage[request.id]

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "deleted", 
                        "tid": request.id
                    }
                )
            
            except fastapi.HTTPException:
                raise

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        # for testing/demo purposes only - recalculates all embeddings after changing the model
        @self.application.get("/api/embeddings/recalculate")
        async def embeddings_recalculate():

            try:

                for id, task in self.document_storage.items():
                    self.vector_storage[id] = Application.get_embedding(Application.get_indexable_text(task))

                return fastapi.responses.JSONResponse(
                    content = {
                        "action": "recalculated",
                        "count": len(self.vector_storage)
                    }
                )

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        @self.application.post(
            "/search",
            operation_id = "search",
            summary = "Search",
            description = (
                "Receives user's query related to the Gantt tasks. "
                "Performs semantic vector-based search. "
                "Returns results sorted by similarity score (highest first)."
            ),
            response_model = list[SearchResult]
        )
        async def search(request: SearchRequest) -> list[SearchResult]:

            try:
                
                embedding = Application.get_embedding(request.query)

                response = []

                for id, vector in self.vector_storage.items():

                    product = sum(x * y for x, y in zip(vector, embedding))
                    normX = sum(x * y for x, y in zip(vector, vector)) ** 0.5
                    normY = sum(x * y for x, y in zip(embedding, embedding)) ** 0.5
                    similarity = 0.0 if (normX == 0 or normY == 0) else product / (normX * normY)

                    if similarity > Application.SIMILARITY_THRESHOLD:

                        response.append(
                            SearchResult(
                                id = id, 
                                score = round(similarity, 4)
                            )
                        )

                response.sort(key = lambda record: record.score, reverse = True)

                return response

            except Exception as exception:

                logging.exception(str(exception))
                raise fastapi.HTTPException(status_code = 500, detail = str(exception))

        uvicorn.run(self.application, host = "0.0.0.0", port = 11435)



if __name__ == "__main__":

    application = Application()
