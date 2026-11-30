"""
For more samples please visit https://github.com/Azure-Samples/cognitive-services-speech-sdk
"""

import os
from urllib.parse import urlparse

import azure.cognitiveservices.speech as speechsdk
from dotenv import load_dotenv

load_dotenv()

endpoint_url = "https://azure-foundry-eastus.cognitiveservices.azure.com/"

parsed = urlparse(endpoint_url)
base_endpoint = f"{parsed.scheme}://{parsed.netloc}"

speech_key = os.environ["AZURE_OPENAI_API_KEY"]
speech_config = speechsdk.SpeechConfig(subscription=speech_key, endpoint=base_endpoint)
speech_config.speech_synthesis_voice_name = "en-US-Harper:MAI-Voice-2"
# speech_config.speech_synthesis_voice_name = "en-US-Ethan:MAI-Voice-2"
# speech_config.speech_synthesis_voice_name = "en-US-Grant:MAI-Voice-2"
# speech_config.speech_synthesis_voice_name = "en-US-Iris:MAI-Voice-2"
# speech_config.speech_synthesis_voice_name = "en-US-Jasper:MAI-Voice-2"
# speech_config.speech_synthesis_voice_name = "en-US-Olivia:MAI-Voice-2"
# Newer full-fidelity model:
# speech_config.speech_synthesis_voice_name = "en-US-Sage:MAI-Voice-2.1"
# speech_config.speech_synthesis_voice_name = "en-GB-Emily:MAI-Voice-2.1"
# speech_config.speech_synthesis_voice_name = "en-GB-Harry:MAI-Voice-2.1"

# use the default speaker as audio output.
speech_synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config)

text = "Hello, welcome to Azure AI Foundry!"

result = speech_synthesizer.speak_text_async(text).get()

# Check result
if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
    print("Speech synthesized for text [{}]".format(text))
elif result.reason == speechsdk.ResultReason.Canceled:
    cancellation_details = result.cancellation_details
    print("Speech synthesis canceled: {}".format(cancellation_details.reason))
    if cancellation_details.reason == speechsdk.CancellationReason.Error:
        print("Error details: {}".format(cancellation_details.error_details))
