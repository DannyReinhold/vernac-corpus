import archive.annotation.adapter.outbound.dto.AnnotationMapperDtos.AnnotationUpdate;
import archive.annotation.adapter.outbound.mapping.AnnotationMapperMappings;
import hatchery.trayindex.adapter.inbound.event.IndexRecordedTray;
import hatchery.trayindex.domain.TrayLabel;
import hatchery.trayindex.domain.TrayLabelRecorded;
import hatchery.trayindex.usecase.RecordTray;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.UUID;
import kinetoscope.screening.adapter.inbound.http.ScreeningApi;
import kinetoscope.screening.adapter.inbound.http.ScreeningApiErrors;
import kinetoscope.screening.usecase.CreateScreening;
import luthier.intake.domain.InstrumentCode;
import luthier.intake.domain.IntakePolicy;
import luthier.intake.domain.IntakeResult;
import luthier.intake.usecase.InspectInstrument;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.vernac.runtime.DomainEvent;
import org.vernac.runtime.EventId;
import org.vernac.runtime.VernacDomainException;
import org.vernac.runtime.events.EventHandler;
import org.vernac.runtime.events.EventStorage;
import tools.jackson.databind.json.JsonMapper;
import weatherstation.calibration.adapter.outbound.FixedCalibratedSensor;
import weatherstation.calibration.usecase.ReadCalibratedSensor;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

class BehaviorChecks {
    static void require(boolean passed, String label) {
        if (!passed) throw new AssertionError(label);
        System.out.println("PASS: " + label);
    }

    static void service() {
        var beans = new DefaultListableBeanFactory();
        var inspect = new InspectInstrument(beans.getBeanProvider(EventHandler.class), new IntakePolicy());
        require(inspect.execute(InstrumentCode.of("A-42")) == IntakeResult.ACCEPTED, "service.accepted");
        try {
            inspect.execute(InstrumentCode.of("DEMO-42"));
            throw new AssertionError("service.demo-rejected");
        } catch (VernacDomainException rejected) {
            require("DemoInstrument".equals(rejected.getMessage()), "service.demo-rejected");
        }
    }

    static void port() {
        var beans = new DefaultListableBeanFactory();
        var events = beans.getBeanProvider(EventHandler.class);
        var config = new MockEnvironment().withProperty("weatherstation.calibration.offset", "25");
        var read = new ReadCalibratedSensor(events, new FixedCalibratedSensor(config));
        require(read.execute().tenths() == 175, "port.configured-offset");
        config.setProperty("weatherstation.calibration.offset", "-8");
        var recalibrated = new ReadCalibratedSensor(events, new FixedCalibratedSensor(config));
        require(recalibrated.execute().tenths() == 142, "port.negative-offset");
    }

    static final class RecordingStorage implements EventStorage {
        final LinkedHashMap<EventId, DomainEvent> entries = new LinkedHashMap<>();

        public String eventType() { return "hatchery.trayindex.TrayLabelRecorded"; }
        public String listenerId() { return eventType() + ".testStorage"; }
        public Class<? extends DomainEvent> eventClass() { return TrayLabelRecorded.class; }
        public DomainEvent load(EventId id) { return entries.get(id); }
        public void persist(DomainEvent event, List<String> deferredListeners) {
            if (!deferredListeners.isEmpty() || entries.putIfAbsent(event.eventId(), event) != null) {
                throw new AssertionError("Unexpected event recording or deferred delivery");
            }
        }
    }

    static void event() {
        var beans = new DefaultListableBeanFactory();
        var events = beans.getBeanProvider(EventHandler.class);
        var caught = new ArrayList<TrayLabel>();
        beans.registerSingleton("indexRecordedTray", new IndexRecordedTray(events, caught::add));
        var storage = new RecordingStorage();
        beans.registerSingleton("eventStorage", storage);
        var database = new DriverManagerDataSource("jdbc:h2:mem:trayindex", "sa", "");
        var transaction = new TransactionTemplate(new DataSourceTransactionManager(database));
        var record = new RecordTray(events);
        var first = TrayLabel.of("Tray A");
        var second = TrayLabel.of("Tray B");
        require(first.equals(transaction.execute(status -> record.execute(first))) && caught.equals(List.of(first)),
                "event.synchronous-delivery");
        require(second.equals(transaction.execute(status -> record.execute(second))) && caught.equals(List.of(first, second)),
                "event.payload-order-and-no-duplicates");
        require(storage.entries.values().stream().map(TrayLabelRecorded.class::cast)
                .map(TrayLabelRecorded::trayLabel).toList().equals(List.of(first, second)),
                "event.recording-contract");
    }

    static void patch() {
        var json = JsonMapper.builder().build();
        var assigned = AnnotationMapperMappings.summarize(json.readValue("{\"text\":\"seal\"}", AnnotationUpdate.class));
        require(assigned.length().value().orElseThrow() == 4, "patch.set-length");
        var cleared = AnnotationMapperMappings.summarize(json.readValue("{\"text\":null}", AnnotationUpdate.class));
        require(cleared.length().isClear() && json.readTree(json.writeValueAsString(cleared)).get("length").isNull(),
                "patch.explicit-null-clears");
        var unchanged = AnnotationMapperMappings.summarize(json.readValue("{}", AnnotationUpdate.class));
        require(unchanged.length().isUnchanged() && !json.readTree(json.writeValueAsString(unchanged)).has("length"),
                "patch.omitted-is-unchanged");
    }

    static void http() throws Exception {
        var beans = new DefaultListableBeanFactory();
        var mvc = MockMvcBuilders.standaloneSetup(
                new ScreeningApi(new CreateScreening(beans.getBeanProvider(EventHandler.class))))
                .setControllerAdvice(new ScreeningApiErrors()).build();
        var json = JsonMapper.builder().build();
        var ok = mvc.perform(post("/screenings").contentType("application/json").content("{\"label\":\"Evening\"}"))
                .andReturn().getResponse();
        var body = json.readTree(ok.getContentAsString());
        require(ok.getStatus() == 201 && "Evening".equals(body.path("label").asString()), "http.created-json");
        UUID.fromString(body.path("id").asString());
        System.out.println("PASS: http.response-id");
        var malformed = mvc.perform(post("/screenings").contentType("application/json").content("{"))
                .andReturn().getResponse();
        require(malformed.getStatus() == 400 && malformed.getContentAsString().contains("INVALID_REQUEST"),
                "http.malformed-json");
        var invalid = mvc.perform(post("/screenings").contentType("application/json").content("{\"label\":\" \"}"))
                .andReturn().getResponse();
        require(invalid.getStatus() == 422 && invalid.getContentAsString().contains("INVALID_LABEL"),
                "http.domain-validation");
    }

    public static void main(String[] args) throws Exception {
        switch (args[0]) {
            case "service" -> service();
            case "port" -> port();
            case "event" -> event();
            case "patch" -> patch();
            case "http" -> http();
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
