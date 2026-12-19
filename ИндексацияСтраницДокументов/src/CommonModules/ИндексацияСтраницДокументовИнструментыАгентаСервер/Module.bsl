#Область ПрограммныйИнтерфейс

// Возвращает описания инструментов агента в формате JSON-схем.
//
// Состав и тексты дословно из замороженного контракта cloud_mcp_contract.json:
// browse_documents, get_document, get_document_structure, get_page_content,
// remove_document.
//
// Возвращаемое значение:
//  Массив из Структура - описания инструментов: Имя, Описание, Схема, Аннотации.
//
Функция ОписаниеИнструментов() Экспорт
	
	Чтение = Новый ЧтениеJSON;
	Чтение.УстановитьСтроку(ТекстКонтрактаИнструментов());
	Контракт = ПрочитатьJSON(Чтение);
	Чтение.Закрыть();
	Если ТипЗнч(Контракт) <> Тип("Структура") Тогда
		ВызватьИсключение НСтр("ru = 'Контракт инструментов агента не читается'");
	КонецЕсли;
	
	Описания = Новый Массив;
	Для Каждого Инструмент Из Контракт Цикл
		Описание = Новый Структура("Имя, Описание, Схема, Аннотации",
			Инструмент.Ключ, Инструмент.Значение.description,
			Инструмент.Значение.schema, Инструмент.Значение.annotations);
		Описания.Добавить(Описание);
	КонецЦикла;
	
	Возврат Описания;
	
КонецФункции

// Выполняет инструмент агента и возвращает результат в формате MCP.
//
// Параметры:
//  ИмяИнструмента - Строка - имя инструмента;
//  Аргументы - Структура - аргументы вызова инструмента.
//
// Возвращаемое значение:
//  Структура - результат выполнения: Результат, Ошибка.
//
Функция ВыполнитьИнструмент(ИмяИнструмента, Аргументы) Экспорт
	
	ВызватьИсключение НСтр("ru = 'Не реализовано: этап 08'");
	
КонецФункции

// Выполняет поиск по дереву структуры документов.
//
// Параметры:
//  Аргументы - Структура - аргументы инструмента search.
//
// Возвращаемое значение:
//  Структура - результат поиска.
//
Функция ИнструментПоиск(Аргументы) Экспорт
	
	ВызватьИсключение НСтр("ru = 'Не реализовано: этап 08'");
	
КонецФункции

// Возвращает тексты указанных страниц документа.
//
// Параметры:
//  Аргументы - Структура - аргументы инструмента get_page_content.
//
// Возвращаемое значение:
//  Структура - тексты страниц.
//
Функция ИнструментТекстыСтраниц(Аргументы) Экспорт
	
	ВызватьИсключение НСтр("ru = 'Не реализовано: этап 08'");
	
КонецФункции

#КонецОбласти

#Область СлужебныйПрограммныйИнтерфейс

// Обработчик маршрута POST /mcp.
//
// Параметры:
//  Запрос - Структура - параметры HTTP-запроса.
//
// Возвращаемое значение:
//  Структура - ответ HTTP-сервиса в формате JSON-RPC 2.0.
//
Функция ОбработчикMCPЗавершенияPOST(Запрос) Экспорт
	
	Возврат ИндексацияСтраницДокументовДокументыСервер.ОтветЗаглушка();
	
КонецФункции


// Возвращает JSON-текст замороженного контракта инструментов агента.
//
// Возвращаемое значение:
//  Строка - JSON: объект tools контракта cloud_mcp_contract.json.
//
Функция ТекстКонтрактаИнструментов() Экспорт
	
	Строки = Новый Массив;
	Строки.Добавить("{");
	Строки.Добавить("  ""browse_documents"": {");
	Строки.Добавить("    ""annotations"": {");
	Строки.Добавить("      ""readOnlyHint"": true,");
	Строки.Добавить("      ""openWorldHint"": false");
	Строки.Добавить("    },");
	Строки.Добавить("    ""description"": ""Primary document retrieval tool. After orienting with get_folder_structure() (when available), use this for all document-related questions. The bare call returns root-level sub-folders and documents; pass folder_id to drill into a sub-folder level by level. Use sort=\""relevance\"" + query for semantic ranking. Do NOT jump to search_documents() first — it is an escalation path, only after browse_documents(sort=\""relevance\"") has failed."",");
	Строки.Добавить("    ""schema"": {");
	Строки.Добавить("      ""type"": ""object"",");
	Строки.Добавить("      ""properties"": {");
	Строки.Добавить("        ""folder_id"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""default"": ""root"",");
	Строки.Добавить("          ""description"": ""Folder scope (default \""root\""). Pass a specific folder ID to scope into that folder, or \""root\"" to reference the library root. The read-only \""shared-with-me\"" and \""following\"" folders live at the library root — pass one of those ids to browse them. Copy any folder_id verbatim from a browse/tree response, never construct one. Combine with `recursive` to control breadth.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""recursive"": {");
	Строки.Добавить("          ""type"": ""boolean"",");
	Строки.Добавить("          ""default"": false,");
	Строки.Добавить("          ""description"": ""Whether to include documents from descendant folders. When false (default), returns the direct contents of folder_id along with its sub-folders — prefer this for level-by-level exploration so you retain folder hierarchy context. When true, flattens all descendant documents into one list and omits sub-folders — use only when a non-recursive browse of the target folder returned no relevant results and you need to widen the scope, or the user explicitly requests a flat listing.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""sort"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""enum"": [");
	Строки.Добавить("            ""time"",");
	Строки.Добавить("            ""relevance""");
	Строки.Добавить("          ],");
	Строки.Добавить("          ""default"": ""time"",");
	Строки.Добавить("          ""description"": ""Sort order. \""time\"" (default) sorts by upload date (newest first); \""relevance\"" orders documents by semantic relevance to `query`. Relevance also works inside the read-only shared folders — pass their folder_id — but at the library root it ranks only your own documents.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""query"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""description"": ""Search query for relevance ranking. Required when sort=\""relevance\"".""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""offset"": {");
	Строки.Добавить("          ""type"": ""integer"",");
	Строки.Добавить("          ""minimum"": 0,");
	Строки.Добавить("          ""maximum"": 9007199254740991,");
	Строки.Добавить("          ""default"": 0,");
	Строки.Добавить("          ""description"": ""Zero-based pagination offset. Pass the value of `next_offset` from the previous response to fetch the next page.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""limit"": {");
	Строки.Добавить("          ""type"": ""number"",");
	Строки.Добавить("          ""minimum"": 1,");
	Строки.Добавить("          ""maximum"": 50,");
	Строки.Добавить("          ""default"": 10,");
	Строки.Добавить("          ""description"": ""Number of documents to return per page (1-50, default 10)""");
	Строки.Добавить("        }");
	Строки.Добавить("      },");
	Строки.Добавить("      ""required"": []");
	Строки.Добавить("    }");
	Строки.Добавить("  },");
	Строки.Добавить("  ""get_document"": {");
	Строки.Добавить("    ""annotations"": {");
	Строки.Добавить("      ""readOnlyHint"": true,");
	Строки.Добавить("      ""openWorldHint"": false");
	Строки.Добавить("    },");
	Строки.Добавить("    ""description"": ""Check a document's processing status and metadata. `status` is one of \""pending\"", \""queued\"", \""processing\"", \""completed\"", or \""failed\"" — call this before `get_document_structure()` or `get_page_content()` to confirm the document is ready."",");
	Строки.Добавить("    ""schema"": {");
	Строки.Добавить("      ""type"": ""object"",");
	Строки.Добавить("      ""properties"": {");
	Строки.Добавить("        ""doc_name"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""minLength"": 1,");
	Строки.Добавить("          ""description"": ""Copy the `name` field verbatim from a browse_documents() or search_documents() response (case-sensitive, include extension). Example: \""Q3 Report.pdf\"". If the response shows two documents with the same name, pass `folder_id` alongside to disambiguate.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""folder_id"": {");
	Строки.Добавить("          ""anyOf"": [");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""string""");
	Строки.Добавить("            },");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""null""");
	Строки.Добавить("            }");
	Строки.Добавить("          ],");
	Строки.Добавить("          ""description"": ""Disambiguator for same-name documents. Copy the `folder_id` from the intended browse/search result; use \""root\"" for root-level documents, or \""shared-with-me\""/\""following\"" for the read-only folders at the library root; omit if `doc_name` is unique. Copy any folder_id verbatim from a browse_documents()/get_folder_structure() response, never construct one.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""wait_for_completion"": {");
	Строки.Добавить("          ""type"": ""boolean"",");
	Строки.Добавить("          ""default"": false,");
	Строки.Добавить("          ""description"": ""If true and document is processing, automatically wait up to 3 minutes until completed. Reduces repeated tool calls.""");
	Строки.Добавить("        }");
	Строки.Добавить("      },");
	Строки.Добавить("      ""required"": [");
	Строки.Добавить("        ""doc_name""");
	Строки.Добавить("      ]");
	Строки.Добавить("    }");
	Строки.Добавить("  },");
	Строки.Добавить("  ""get_document_structure"": {");
	Строки.Добавить("    ""annotations"": {");
	Строки.Добавить("      ""readOnlyHint"": true,");
	Строки.Добавить("      ""openWorldHint"": false");
	Строки.Добавить("    },");
	Строки.Добавить("    ""description"": ""Extract a document's hierarchical outline (headers, sections, page references). REQUIRED for documents over 20 pages — call this first to locate relevant sections, then pass their page numbers to `get_page_content()`. Use the `part` parameter to iterate large outlines until `pagination.has_more` is false."",");
	Строки.Добавить("    ""schema"": {");
	Строки.Добавить("      ""type"": ""object"",");
	Строки.Добавить("      ""properties"": {");
	Строки.Добавить("        ""doc_name"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""minLength"": 1,");
	Строки.Добавить("          ""description"": ""Copy the `name` field verbatim from a browse_documents() or search_documents() response (case-sensitive, include extension). Example: \""Q3 Report.pdf\"". If the response shows two documents with the same name, pass `folder_id` alongside to disambiguate.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""folder_id"": {");
	Строки.Добавить("          ""anyOf"": [");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""string""");
	Строки.Добавить("            },");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""null""");
	Строки.Добавить("            }");
	Строки.Добавить("          ],");
	Строки.Добавить("          ""description"": ""Disambiguator for same-name documents. Copy the `folder_id` from the intended browse/search result; use \""root\"" for root-level documents, or \""shared-with-me\""/\""following\"" for the read-only folders at the library root; omit if `doc_name` is unique. Copy any folder_id verbatim from a browse_documents()/get_folder_structure() response, never construct one.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""part"": {");
	Строки.Добавить("          ""type"": ""integer"",");
	Строки.Добавить("          ""minimum"": 1,");
	Строки.Добавить("          ""maximum"": 9007199254740991,");
	Строки.Добавить("          ""default"": 1,");
	Строки.Добавить("          ""description"": ""Part number for pagination (1-based, default 1). For large outlines, increment until the response's `pagination.has_more` becomes false.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""wait_for_completion"": {");
	Строки.Добавить("          ""type"": ""boolean"",");
	Строки.Добавить("          ""default"": false,");
	Строки.Добавить("          ""description"": ""If true and document is processing, automatically wait up to 3 minutes until completed. Reduces repeated tool calls.""");
	Строки.Добавить("        }");
	Строки.Добавить("      },");
	Строки.Добавить("      ""required"": [");
	Строки.Добавить("        ""doc_name""");
	Строки.Добавить("      ]");
	Строки.Добавить("    }");
	Строки.Добавить("  },");
	Строки.Добавить("  ""get_page_content"": {");
	Строки.Добавить("    ""annotations"": {");
	Строки.Добавить("      ""readOnlyHint"": true,");
	Строки.Добавить("      ""openWorldHint"": false");
	Строки.Добавить("    },");
	Строки.Добавить("    ""description"": ""Extract page content from a processed document. Use tight, targeted page ranges — never the whole document at once. For documents over 20 pages, call `get_document_structure()` first to pick relevant sections. Embedded image paths in the response feed into `get_document_image()`."",");
	Строки.Добавить("    ""schema"": {");
	Строки.Добавить("      ""type"": ""object"",");
	Строки.Добавить("      ""properties"": {");
	Строки.Добавить("        ""doc_name"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""minLength"": 1,");
	Строки.Добавить("          ""description"": ""Copy the `name` field verbatim from a browse_documents() or search_documents() response (case-sensitive, include extension). Example: \""Q3 Report.pdf\"". If the response shows two documents with the same name, pass `folder_id` alongside to disambiguate.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""folder_id"": {");
	Строки.Добавить("          ""anyOf"": [");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""string""");
	Строки.Добавить("            },");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""null""");
	Строки.Добавить("            }");
	Строки.Добавить("          ],");
	Строки.Добавить("          ""description"": ""Disambiguator for same-name documents. Copy the `folder_id` from the intended browse/search result; use \""root\"" for root-level documents, or \""shared-with-me\""/\""following\"" for the read-only folders at the library root; omit if `doc_name` is unique. Copy any folder_id verbatim from a browse_documents()/get_folder_structure() response, never construct one.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""pages"": {");
	Строки.Добавить("          ""type"": ""string"",");
	Строки.Добавить("          ""minLength"": 1,");
	Строки.Добавить("          ""pattern"": ""^(\\d+(-\\d+)?)(,\\s*\\d+(-\\d+)?)*$"",");
	Строки.Добавить("          ""description"": ""Page specification: \""5\"", \""3,7,10\"", \""5-10\"", or \""1-3,7,9-12\""""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""wait_for_completion"": {");
	Строки.Добавить("          ""type"": ""boolean"",");
	Строки.Добавить("          ""default"": false,");
	Строки.Добавить("          ""description"": ""If true and document is processing, automatically wait up to 3 minutes until completed. Reduces repeated tool calls.""");
	Строки.Добавить("        }");
	Строки.Добавить("      },");
	Строки.Добавить("      ""required"": [");
	Строки.Добавить("        ""doc_name"",");
	Строки.Добавить("        ""pages""");
	Строки.Добавить("      ]");
	Строки.Добавить("    }");
	Строки.Добавить("  },");
	Строки.Добавить("  ""remove_document"": {");
	Строки.Добавить("    ""annotations"": {");
	Строки.Добавить("      ""readOnlyHint"": false,");
	Строки.Добавить("      ""destructiveHint"": true,");
	Строки.Добавить("      ""idempotentHint"": true,");
	Строки.Добавить("      ""openWorldHint"": false");
	Строки.Добавить("    },");
	Строки.Добавить("    ""description"": ""Permanently delete documents and all associated data. Only invoke when the user explicitly names the documents AND confirms deletion. Returns `results` — one entry per requested document: `{ doc_name, status: \""deleted\"" | \""not_found\"" | \""failed\"", error? }`. Inspect each entry for per-document failures. This action is irreversible."",");
	Строки.Добавить("    ""schema"": {");
	Строки.Добавить("      ""type"": ""object"",");
	Строки.Добавить("      ""properties"": {");
	Строки.Добавить("        ""doc_names"": {");
	Строки.Добавить("          ""type"": ""array"",");
	Строки.Добавить("          ""items"": {");
	Строки.Добавить("            ""type"": ""string"",");
	Строки.Добавить("            ""minLength"": 1");
	Строки.Добавить("          },");
	Строки.Добавить("          ""minItems"": 1,");
	Строки.Добавить("          ""maxItems"": 10,");
	Строки.Добавить("          ""description"": ""Array of document names to delete. Each name must be copied verbatim from the `name` field of a browse_documents() or search_documents() response (case-sensitive, include extension). Example: [\""Q3 Report.pdf\"", \""draft.pdf\""]. Max 10 per call.""");
	Строки.Добавить("        },");
	Строки.Добавить("        ""folder_id"": {");
	Строки.Добавить("          ""anyOf"": [");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""string""");
	Строки.Добавить("            },");
	Строки.Добавить("            {");
	Строки.Добавить("              ""type"": ""null""");
	Строки.Добавить("            }");
	Строки.Добавить("          ],");
	Строки.Добавить("          ""description"": ""Disambiguator for same-name documents. Copy the `folder_id` from the intended browse/search result; use \""root\"" for root-level documents, or \""shared-with-me\""/\""following\"" for the read-only folders at the library root; omit if `doc_name` is unique. Copy any folder_id verbatim from a browse_documents()/get_folder_structure() response, never construct one.""");
	Строки.Добавить("        }");
	Строки.Добавить("      },");
	Строки.Добавить("      ""required"": [");
	Строки.Добавить("        ""doc_names""");
	Строки.Добавить("      ]");
	Строки.Добавить("    }");
	Строки.Добавить("  }");
	Строки.Добавить("}");
	
	Возврат СтрСоединить(Строки, Символы.ПС);
	
КонецФункции

#КонецОбласти
