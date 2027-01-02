"""Reuse the existing HTTP transport for the session provider."""
import json, os
from urllib.error import HTTPError
from .research import request

class OpenAIProvider:
    def __init__(self,model="gpt-6-luna",key=None,transport=request,effort=None):
        self.key=key or os.environ.get("OPENAI_API_KEY")
        if not self.key: raise ValueError("OPENAI_API_KEY required")
        self.model=model
        self.transport=transport
        self.effort=effort
    def __call__(self,prompt,data):
        payload={"model":self.model,"instructions":prompt,"input":json.dumps(data,ensure_ascii=False),"store":False}
        if self.effort: payload["reasoning"]={"effort":self.effort}
        try: response=self.transport("https://api.openai.com/v1/responses",self.key,payload)
        except HTTPError as error:
            if error.code!=400 or not self.effort: raise
            self.effort=None  # this model does not take that setting
            return self(prompt,data)
        if response.get("status")!="completed": raise ValueError("Incomplete OpenAI response")
        text="".join(p["text"] for item in response.get("output",[]) if item.get("type")=="message" for p in item.get("content",[]) if p.get("type")=="output_text")
        if not text.strip(): raise ValueError("Empty OpenAI response")
        return text
