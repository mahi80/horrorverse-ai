# Structured Hindi-first story engine

`OllamaStoryProvider.generate_story_package` asks a local Ollama model for
schema-constrained JSON and validates the result with Pydantic before returning
it. The package includes a title, logline, synopsis, opening hook, climax,
ending, character bible, and ordered scenes. Each scene carries narration,
dialogue, visual prompt, duration, sound notes, and character references.

Hindi is the default output language:

```python
from horrorverse.ollama import OllamaStoryProvider

provider = OllamaStoryProvider(model="your-installed-model-tag")
episode = provider.generate_story_package(
    "एक बंद रेलवे स्टेशन पर रात का चौकीदार हर रात एक ऐसी ट्रेन सुनता है "
    "जो सरकारी रिकॉर्ड में मौजूद नहीं है।",
    target_minutes=8,
    language="hi",
)
print(episode.model_dump_json(indent=2))
```

Set `language="en"` for an English package. The local model must already be
available in Ollama; this code does not pull model weights. The schema checks
sequential scene numbering and rejects references to undeclared characters.
Generation quality, runtime fit, cultural/language quality and GPU/RAM use
still require evaluation against the selected model on the target WSL machine.
