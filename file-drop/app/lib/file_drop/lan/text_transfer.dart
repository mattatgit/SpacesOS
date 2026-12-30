/// The receiver keeps the most recent message in memory while the app runs.
class ReceivedText {
  const ReceivedText(this.text);
  final String text;
}

const maxTextCharacters = 100000;

bool exceedsTextLimit(String text) =>
    text.length > maxTextCharacters && text.runes.length > maxTextCharacters;

bool isSendableText(String text) =>
    !exceedsTextLimit(text) && text.trim().isNotEmpty;
