# ndi-multiview

A simple python application to view multiple NDI streams at once.

## Features

1. Multiview of selected streams with a clock
1. Individual view of streams
1. Built in HTTP server to allow control with companion

## Development

To get started with development, you will require poetry (not strictly
required but will make your life easier). Then you can run the following
commands to get started.

Additionally, you may need to download the NDI SDK, check cyndilib docs
for more details.

```
poetry install
poetry run ndiview
```

## Docs

### Companion endpoints

| Method | Path                     | Description                       |
| ------ | ------------------------ | --------------------------------- |
| GET    | /views                   | JSON list of available view names |
| POST   | /switch?view=<name>      | switch to view                    |
| POST   | /switch?index=<int>      | switch by 0-based index           |
| GET    | /status                  | current view name + source list   |
| GET    | /sources                 | available NDI sources             |
| POST   | /reconnect?source=<name> | force reconnect a source          |

### Settings / Config File

The config file is stored as JSON in `<USER
HOME>/.ndi_multiview/settings.json`. See
[settings_manager.py](/ndiview/settings_manager.py) for more details.
