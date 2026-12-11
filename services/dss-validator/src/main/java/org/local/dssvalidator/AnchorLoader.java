package org.local.dssvalidator;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;
import java.util.stream.Stream;

/**
 * Loads pinned trust anchors from a directory of PEM/DER certificates.
 * No default or bundled anchors: an absent/empty directory yields an empty
 * list, which the service turns into unverifiable-offline (never valid).
 */
final class AnchorLoader {

    private AnchorLoader() {
    }

    static List<X509Certificate> load(Path dir) throws IOException, java.security.cert.CertificateException {
        List<X509Certificate> certs = new ArrayList<>();
        if (dir == null || !Files.isDirectory(dir)) {
            return certs;
        }
        List<Path> files;
        try (Stream<Path> stream = Files.list(dir)) {
            files = stream.filter(Files::isRegularFile)
                    .filter(AnchorLoader::isCertFile)
                    .sorted(Comparator.comparing(p -> p.getFileName().toString()))
                    .toList();
        }
        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        for (Path file : files) {
            byte[] data = Files.readAllBytes(file);
            // generateCertificates handles a PEM bundle (multiple blocks) and DER.
            try (var in = new ByteArrayInputStream(data)) {
                for (var cert : factory.generateCertificates(in)) {
                    certs.add((X509Certificate) cert);
                }
            }
        }
        return certs;
    }

    private static boolean isCertFile(Path path) {
        String name = path.getFileName().toString().toLowerCase();
        return name.endsWith(".pem") || name.endsWith(".crt") || name.endsWith(".cer")
                || name.endsWith(".der");
    }

    static String sha256Hex(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
