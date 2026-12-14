from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from assistant.agent import MAX_HISTORY_TURNS, answer
from assistant.llm import LLMError, LLMNotConfigured


class HistoryItem(serializers.Serializer):
    role = serializers.ChoiceField(choices=['user', 'assistant'])
    text = serializers.CharField(max_length=4000, trim_whitespace=True)


class ChatRequest(serializers.Serializer):
    question = serializers.CharField(max_length=500, trim_whitespace=True)
    history = HistoryItem(many=True, required=False, default=list)


@api_view(['POST'])
def chat(request):
    """POST /api/chat {question, history?} -> {answer, tools_used, provider, model, stop}"""
    body = ChatRequest(data=request.data)
    body.is_valid(raise_exception=True)
    try:
        result = answer(body.validated_data['question'], body.validated_data['history'][-MAX_HISTORY_TURNS:])
    except LLMNotConfigured as e:
        return Response({'error': str(e)}, status=503)
    except LLMError as e:
        return Response({'error': str(e)}, status=502)
    return Response(result)
