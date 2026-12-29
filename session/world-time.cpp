#include <QDateTime>
#include <QFile>
#include <QQmlExtensionPlugin>
#include <qqml.h>
#include <QTimeZone>
#include <QVariantMap>

// Resolve an instant directly in the target zone. Converting back through
// the device's wall clock would normalise skipped hours during a DST jump.
class ZoneRules : public QObject {
    Q_OBJECT
    QHash<QString, QTimeZone> zones;
public:
    Q_INVOKABLE QStringList locations() const {
        QStringList ids;
        QFile table(QStringLiteral("@zonetab@"));
        if (table.open(QIODevice::ReadOnly)) {
            while (!table.atEnd()) {
                const auto line = table.readLine().trimmed();
                if (!line.isEmpty() && !line.startsWith('#'))
                    ids.append(QString::fromUtf8(line.split('\t').value(2)));
            }
        }
        return ids;
    }

    Q_INVOKABLE QVariantMap at(const QString &id, qint64 milliseconds) {
        if (!id.isEmpty() && !zones.contains(id))
            zones.insert(id, QTimeZone(id.toUtf8()));
        const auto zone = id.isEmpty() ? QTimeZone::systemTimeZone() : zones.value(id);
        if (!zone.isValid() && !id.isEmpty()) return {};
        const auto instant = zone.isValid() ? QDateTime::fromMSecsSinceEpoch(milliseconds, zone)
                                            : QDateTime::fromMSecsSinceEpoch(milliseconds);
        const auto date = instant.date();
        const auto time = instant.time();
        return {{"zone", zone.isValid() ? QString::fromUtf8(zone.id()) : QStringLiteral("Local")},
                {"day", date.toJulianDay()}, {"date", date.toString("ddd d MMM")},
                {"hour", time.hour()}, {"minute", time.minute()}, {"second", time.second()},
                {"offset", instant.offsetFromUtc() / 60}};
    }
};

class TimePlugin : public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override {
        qmlRegisterType<ZoneRules>(uri, 1, 0, "ZoneRules");
    }
};
#include "time.moc"
