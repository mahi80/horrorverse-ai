# Local story intelligence with Ollama

Horrorverse can call a locally running Ollama server through
`OllamaStoryProvider`. No hosted API key is used.

## Start Ollama

Install Ollama using its official installation instructions, then pull a model
that fits available memory. Example (model choice is not a project default):

```bash
ollama pull llama3.1:8b
ollama serve
```

Keep model files in Ollama's external model store; never place them in Git.

## Python usage

```python
from horrorverse.ollama import OllamaStoryProvider

story = OllamaStoryProvider(model="llama3.1:8b")
screenplay = story.generate_script(
    "A night guard hears a train at a station closed for decades.", 8
)
```

The adapter uses `POST /api/generate` with streaming disabled and a bounded
request timeout. The model tag is configurable in code. It currently returns
plain screenplay text; structured outline/character/scene JSON, prompt versioning,
language-specific style controls, and persistence are subsequent story-engine
tasks. A model must be pulled separately before use.


## Check the local model before generation

```python
from horrorverse.ollama import OllamaStoryProvider

provider = OllamaStoryProvider(model="llama3.1:8b")
installed = provider.list_models()
if not provider.model_available():
    raise RuntimeError(f"Model is not installed. Available models: {installed}")
```

The availability check calls Ollama's local `/api/tags` endpoint. It does not
download or install models. Keep the chosen model tag configurable and record
the exact tag and license review with the workstation's model-evaluation notes.
