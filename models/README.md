# Wake-word models

`python -m jarvis listen` looks for `hey_jarvis.onnx` in this folder (or in
`./models` relative to the working directory).

Download a model from the openWakeWord project
(https://github.com/dscripka/openWakeWord) — `hey_jarvis.onnx` is the
built-in default phrase — and drop it here. The model is loaded only when
`listen` starts; the rest of the core does not need it.
