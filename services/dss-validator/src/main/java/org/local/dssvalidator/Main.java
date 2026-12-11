package org.local.dssvalidator;

import com.sun.net.httpserver.HttpServer;
import eu.europa.esig.dss.enumerations.Indication;
import eu.europa.esig.dss.enumerations.SubIndication;
import eu.europa.esig.dss.enumerations.ValidationLevel;
import eu.europa.esig.dss.model.DSSDocument;
import eu.europa.esig.dss.model.InMemoryDocument;
import eu.europa.esig.dss.model.x509.CertificateToken;
import eu.europa.esig.dss.spi.signature.AdvancedSignature;
import eu.europa.esig.dss.spi.validation.CertificateVerifier;
import eu.europa.esig.dss.spi.validation.CertificateVerifierBuilder;
import eu.europa.esig.dss.spi.validation.CommonCertificateVerifier;
import eu.europa.esig.dss.spi.x509.CommonTrustedCertificateSource;
import eu.europa.esig.dss.validation.SignedDocumentValidator;
import eu.europa.esig.dss.validation.reports.Reports;
import eu.europa.esig.dss.simplereport.SimpleReport;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.cert.X509Certificate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;

/**
 * Thin offline EU DSS verdict service (JDK HttpServer, no framework).
 *
 * POST /validate  multipart/form-data: field 'document', optional 'original'
 *                 (detached content). JSON verdict for the FIRST signature.
 * GET  /healthz   -> ok
 *
 * DSS is used as libraries linked via Maven only (LGPL-2.1): no DSS source
 * is copied or merged into this codebase.
 */
public final class Main {

    private static final int MAX_BODY_BYTES = 26 * 1024 * 1024;
    private static final byte[] SIGNED_DATA_OID = hex("06092a864886f70d010702");
    private static final DateTimeFormatter ISO =
            DateTimeFormatter.ISO_INSTANT.withZone(ZoneOffset.UTC);

    private final List<X509Certificate> anchors;

    private Main(List<X509Certificate> anchors) {
        this.anchors = anchors;
    }

    public static void main(String[] args) throws Exception {
        Path anchorDir = Path.of(envOr("DSS_TRUST_ANCHOR_DIR", "/anchors"));
        List<X509Certificate> anchors = AnchorLoader.load(anchorDir);
        for (X509Certificate cert : anchors) {
            System.out.println("trust-anchor sha256=" + AnchorLoader.sha256Hex(cert.getEncoded())
                    + " subject=" + cert.getSubjectX500Principal().getName());
        }
        System.out.println("dss-validator ready anchors=" + anchors.size()
                + " anchorDir=" + anchorDir);
        int port = Integer.parseInt(envOr("PORT", "8080"));
        Main service = new Main(anchors);
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.createContext("/healthz", exchange -> {
            byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        });
        server.createContext("/validate", service::handleValidate);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("listening port=" + port);
    }

    private void handleValidate(com.sun.net.httpserver.HttpExchange exchange) throws IOException {
        try {
            if (!"POST".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, errorJson("method_not_allowed").getBytes(StandardCharsets.UTF_8));
                return;
            }
            byte[] body = readLimited(exchange);
            Map<String, Part> parts = parseMultipart(exchange.getRequestHeaders().getFirst("Content-Type"), body);
            Part document = parts.get("document");
            if (document == null || document.data().length == 0) {
                respond(exchange, 400, errorJson("missing_document_field").getBytes(StandardCharsets.UTF_8));
                return;
            }
            Part original = parts.get("original");
            respond(exchange, 200, validate(document, original).getBytes(StandardCharsets.UTF_8));
        } catch (IllegalArgumentException e) {
            respond(exchange, 413, errorJson(e.getMessage()).getBytes(StandardCharsets.UTF_8));
        }
    }

    private String validate(Part document, Part original) {
        try {
            DSSDocument doc = new InMemoryDocument(document.data(),
                    document.filename() != null ? document.filename() : "document");
            SignedDocumentValidator validator = SignedDocumentValidator.fromDocument(doc);
            validator.setCertificateVerifier(offlineVerifier());
            validator.setValidationLevel(ValidationLevel.BASIC_SIGNATURES);
            if (original != null && original.data().length > 0) {
                DSSDocument detached = new InMemoryDocument(original.data(),
                        original.filename() != null ? original.filename() : "original");
                validator.setDetachedContents(List.of(detached));
            }
            Reports reports = validator.validateDocument();
            SimpleReport report = reports.getSimpleReport();
            int count = report.getSignaturesCount();
            String firstId = count > 0 ? report.getFirstSignatureId() : null;
            Indication indication = firstId != null ? report.getIndication(firstId) : Indication.NO_SIGNATURE_FOUND;
            SubIndication sub = firstId != null ? report.getSubIndication(firstId) : null;
            String outcome = VerdictMapper.map(indication, sub, count, !anchors.isEmpty(), errorKeys(report, firstId));
            if (firstId != null) {
                for (var message : report.getAdESValidationErrors(firstId)) {
                    System.err.println("dss-validation-error key=" + message.getKey() + " value=" + message.getValue());
                }
                for (var message : report.getAdESValidationWarnings(firstId)) {
                    System.err.println("dss-validation-warning key=" + message.getKey() + " value=" + message.getValue());
                }
            }
            String signerSha = signerCertSha256(validator);
            Date signingTime = firstId != null ? report.getSigningTime(firstId) : null;
            return verdictJson(outcome, indication, sub, signerSha, signingTime, count);
        } catch (Throwable e) {
            // DSS could not even parse/analyse the input. A claimed signature
            // (CMS SignedData OID present, or PDF with a signature dictionary
            // reference) that DSS rejects is invalid; anything else carries
            // no signature DSS can see, so it is unsigned. With no anchors a
            // claimed signature is unverifiable-offline instead (never valid).
            String outcome;
            if (!looksSigned(document.data())) {
                outcome = "unsigned";
            } else if (anchors.isEmpty()) {
                outcome = "unverifiable-offline";
            } else {
                outcome = "invalid";
            }
            System.err.println("validate failed outcome=" + outcome + " error=" + e);
            return verdictJson(outcome, null, null, null, null, -1);
        }
    }

    private CertificateVerifier offlineVerifier() {
        CommonTrustedCertificateSource trusted = new CommonTrustedCertificateSource();
        for (X509Certificate cert : anchors) {
            trusted.addCertificate(new CertificateToken(cert));
        }
        CommonCertificateVerifier verifier = new CommonCertificateVerifier();
        verifier.setTrustedCertSources(trusted);
        // Offline: no OCSP/CRL/AIA fetching. Embedded revocation data only.
        CertificateVerifier offline =
                new CertificateVerifierBuilder(verifier).buildOfflineAndSilentCopy();
        // The offline copy installs an empty TrustAnchorVerifier; restore the
        // pinned anchors explicitly so chain trust checks can succeed.
        eu.europa.esig.dss.spi.validation.TrustAnchorVerifier anchorVerifier =
                eu.europa.esig.dss.spi.validation.TrustAnchorVerifier.createDefaultTrustAnchorVerifier();
        anchorVerifier.setTrustedCertificateSource(trusted);
        offline.setTrustAnchorVerifier(anchorVerifier);
        offline.setTrustedCertSources(trusted);
        return offline;
    }

    private static java.util.Set<String> errorKeys(SimpleReport report, String firstId) {
        java.util.Set<String> keys = new java.util.HashSet<>();
        if (firstId != null) {
            for (var message : report.getAdESValidationErrors(firstId)) {
                keys.add(message.getKey());
            }
        }
        return keys;
    }

    private static String signerCertSha256(SignedDocumentValidator validator) {
        try {
            List<AdvancedSignature> signatures = validator.getSignatures();
            if (signatures == null || signatures.isEmpty()) {
                return null;
            }
            CertificateToken token = signatures.get(0).getSigningCertificateToken();
            return token != null ? AnchorLoader.sha256Hex(token.getEncoded()) : null;
        } catch (Exception e) {
            return null;
        }
    }

    private static boolean looksSigned(byte[] data) {
        if (indexOf(data, SIGNED_DATA_OID, 0) >= 0) {
            return true;
        }
        return indexOf(data, "%PDF-".getBytes(StandardCharsets.US_ASCII), 0) == 0
                && indexOf(data, "/ByteRange".getBytes(StandardCharsets.US_ASCII), 0) >= 0;
    }

    private String verdictJson(String outcome, Indication indication, SubIndication sub,
                               String signerSha, Date signingTime, int signaturesCount) {
        StringBuilder sb = new StringBuilder(256);
        sb.append('{');
        appendField(sb, "verdict", outcome); sb.append(',');
        appendField(sb, "wf04_state", VerdictMapper.wf04State(outcome)); sb.append(',');
        sb.append("\"reason_codes\":[");
        List<String> codes = VerdictMapper.reasonCodes(outcome);
        for (int i = 0; i < codes.size(); i++) {
            if (i > 0) sb.append(',');
            sb.append('"').append(codes.get(i)).append('"');
        }
        sb.append("],");
        appendField(sb, "dss_indication", indication != null ? indication.name() : null); sb.append(',');
        appendField(sb, "dss_sub_indication", sub != null ? sub.name() : null); sb.append(',');
        appendField(sb, "signer_cert_sha256", signerSha); sb.append(',');
        appendField(sb, "signing_time",
                signingTime != null ? ISO.format(signingTime.toInstant()) : null); sb.append(',');
        appendField(sb, "backend", VerdictMapper.BACKEND); sb.append(',');
        sb.append("\"signatures_count\":").append(signaturesCount); sb.append(',');
        sb.append("\"first_signature_only\":true");
        sb.append('}');
        return sb.toString();
    }

    private static void appendField(StringBuilder sb, String name, String value) {
        sb.append('"').append(name).append("\":");
        if (value == null) {
            sb.append("null");
        } else {
            sb.append('"').append(jsonEscape(value)).append('"');
        }
    }

    private static String errorJson(String message) {
        return "{\"error\":\"" + jsonEscape(message == null ? "bad_request" : message) + "\"}";
    }

    private static String jsonEscape(String value) {
        StringBuilder sb = new StringBuilder(value.length() + 8);
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                }
            }
        }
        return sb.toString();
    }

    private static void respond(com.sun.net.httpserver.HttpExchange exchange, int status, byte[] body)
            throws IOException {
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        }
    }

    private static byte[] readLimited(com.sun.net.httpserver.HttpExchange exchange) throws IOException {
        try (var in = exchange.getRequestBody();
             var out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int read;
            int total = 0;
            while ((read = in.read(buffer)) >= 0) {
                total += read;
                if (total > MAX_BODY_BYTES) {
                    throw new IllegalArgumentException("body_too_large");
                }
                out.write(buffer, 0, read);
            }
            return out.toByteArray();
        }
    }

    private record Part(byte[] data, String filename) {
    }

    private static Map<String, Part> parseMultipart(String contentType, byte[] body) {
        Map<String, Part> parts = new HashMap<>();
        if (contentType == null) {
            return parts;
        }
        String boundary = null;
        for (String token : contentType.split(";")) {
            String trimmed = token.trim();
            if (trimmed.startsWith("boundary=")) {
                boundary = trimmed.substring("boundary=".length()).trim();
                if (boundary.startsWith("\"") && boundary.endsWith("\"") && boundary.length() > 1) {
                    boundary = boundary.substring(1, boundary.length() - 1);
                }
            }
        }
        if (boundary == null || boundary.isEmpty()) {
            return parts;
        }
        byte[] marker = ("--" + boundary).getBytes(StandardCharsets.US_ASCII);
        int pos = 0;
        while (true) {
            int start = indexOf(body, marker, pos);
            if (start < 0) break;
            int cursor = start + marker.length;
            if (cursor + 1 < body.length && body[cursor] == '-' && body[cursor + 1] == '-') break;
            if (cursor + 1 < body.length && body[cursor] == '\r' && body[cursor + 1] == '\n') cursor += 2;
            int headerEnd = indexOf(body, new byte[]{'\r', '\n', '\r', '\n'}, cursor);
            if (headerEnd < 0) break;
            String headers = new String(body, cursor, headerEnd - cursor, StandardCharsets.UTF_8);
            int dataStart = headerEnd + 4;
            int next = indexOf(body, marker, dataStart);
            if (next < 0) break;
            int dataEnd = next;
            if (dataEnd >= 2 && body[dataEnd - 2] == '\r' && body[dataEnd - 1] == '\n') dataEnd -= 2;
            String name = dispositionParam(headers, "name");
            if (name != null) {
                parts.put(name, new Part(Arrays.copyOfRange(body, dataStart, dataEnd),
                        dispositionParam(headers, "filename")));
            }
            pos = next;
        }
        return parts;
    }

    private static String dispositionParam(String headers, String key) {
        for (String line : headers.split("\r\n")) {
            if (!line.toLowerCase().startsWith("content-disposition:")) continue;
            for (String token : line.split(";")) {
                String trimmed = token.trim();
                if (trimmed.startsWith(key + "=")) {
                    String value = trimmed.substring(key.length() + 1).trim();
                    if (value.startsWith("\"") && value.endsWith("\"") && value.length() > 1) {
                        value = value.substring(1, value.length() - 1);
                    }
                    return value;
                }
            }
        }
        return null;
    }

    private static int indexOf(byte[] haystack, byte[] needle, int from) {
        if (needle.length == 0) return from;
        outer:
        for (int i = Math.max(0, from); i + needle.length <= haystack.length; i++) {
            for (int j = 0; j < needle.length; j++) {
                if (haystack[i + j] != needle[j]) continue outer;
            }
            return i;
        }
        return -1;
    }

    private static byte[] hex(String value) {
        byte[] out = new byte[value.length() / 2];
        for (int i = 0; i < out.length; i++) {
            out[i] = (byte) Integer.parseInt(value.substring(i * 2, i * 2 + 2), 16);
        }
        return out;
    }

    private static String envOr(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
