// Only a local offscreen Qt editor. Never use a real authentication backend.
#include <QDir>
#include <QGuiApplication>
#include <QInputMethodEvent>
#include <QQuickItem>
#include <QQuickView>
#include <QTest>

int main(int argc, char **argv)
{
    QGuiApplication app(argc, argv);
    QQuickView view;
    view.setSource(QUrl::fromLocalFile(QDir::current().filePath("Fixture.qml")));
    if (view.status() != QQuickView::Ready) return 1;
    view.show();
    if (!QTest::qWaitForWindowActive(&view)) return 2;
    auto *field = view.activeFocusItem();
    auto *card = view.rootObject()->findChild<QQuickItem *>("card");
    if (!field || !card || !field->property("inputMethodHints").isValid()) return 3;

    QInputMethodEvent composing(QStringLiteral("e"), {});
    QCoreApplication::sendEvent(field, &composing);
    if (!card->property("revealed").toBool() || card->property("hasText").toBool()) return 4;
    QInputMethodEvent commit;
    commit.setCommitString(QStringLiteral("é"));
    QCoreApplication::sendEvent(field, &commit);
    if (field != view.activeFocusItem() || field->property("length").toInt() != 1
        || field->property("displayText").toString() != QStringLiteral("●")) return 5;
    QTest::keyClick(&view, Qt::Key_Escape);
    if (card->property("revealed").toBool() || card->property("hasText").toBool()) return 6;
    return 0;
}
