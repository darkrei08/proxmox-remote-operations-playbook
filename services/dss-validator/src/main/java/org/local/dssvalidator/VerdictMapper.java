package org.local.dssvalidator;

import eu.europa.esig.dss.enumerations.Indication;
import eu.europa.esig.dss.enumerations.SubIndication;

import java.util.List;
import java.util.Set;

/**
 * Maps a DSS (Indication, SubIndication) pair for the first signature onto
 * the WF-08 seven-outcome vocabulary. Pure function, unit-testable without
 * running DSS. See docs/document-intelligence/dss-service.md for the table.
 */
final class VerdictMapper {

    static final String BACKEND = "eu-dss-6.5.1";

    private static final Set<SubIndication> REVOKED = Set.of(
            SubIndication.REVOKED, SubIndication.REVOKED_NO_POE, SubIndication.REVOKED_CA_NO_POE);
    private static final Set<SubIndication> EXPIRED = Set.of(
            SubIndication.EXPIRED, SubIndication.NOT_YET_VALID);
    private static final Set<SubIndication> INVALID = Set.of(
            SubIndication.HASH_FAILURE, SubIndication.SIG_CRYPTO_FAILURE,
            SubIndication.FORMAT_FAILURE, SubIndication.SIGNED_DATA_NOT_FOUND,
            SubIndication.NO_SIGNING_CERTIFICATE_FOUND);
    private static final Set<SubIndication> NO_CHAIN = Set.of(
            SubIndication.NO_CERTIFICATE_CHAIN_FOUND, SubIndication.NO_CERTIFICATE_CHAIN_FOUND_NO_POE);
    // Revocation / proof-of-existence data unavailable in offline mode.
    private static final Set<SubIndication> CHECK_UNAVAILABLE = Set.of(
            SubIndication.NO_POE, SubIndication.TRY_LATER,
            SubIndication.OUT_OF_BOUNDS_NOT_REVOKED, SubIndication.OUT_OF_BOUNDS_NO_POE,
            SubIndication.REVOCATION_OUT_OF_BOUNDS_NO_POE);

    private VerdictMapper() {
    }

    static String map(Indication indication, SubIndication subIndication,
                      int signaturesCount, boolean anchorsConfigured) {
        return map(indication, subIndication, signaturesCount, anchorsConfigured, Set.of());
    }

    static String map(Indication indication, SubIndication subIndication,
                      int signaturesCount, boolean anchorsConfigured, Set<String> validationErrorKeys) {
        if (signaturesCount == 0 || indication == Indication.NO_SIGNATURE_FOUND) {
            return "unsigned";
        }
        // No pinned anchor: trust can never be established, never valid.
        if (!anchorsConfigured) {
            return "unverifiable-offline";
        }
        if (subIndication != null) {
            if (REVOKED.contains(subIndication)) {
                return "revoked";
            }
            if (EXPIRED.contains(subIndication)) {
                return "expired";
            }
            if (INVALID.contains(subIndication)) {
                return "invalid";
            }
            if (NO_CHAIN.contains(subIndication)) {
                return "unverifiable-offline";
            }
            if (CHECK_UNAVAILABLE.contains(subIndication)) {
                return "check-unavailable";
            }
        }
        // DSS conclusively detected the claimed signing time outside the signing
        // certificate validity range (BBB_SAV_ISQPSTWSCVR_ANS) even when the
        // overall sub-indication is masked by missing revocation data. A
        // conclusive expiry must not be downgraded to check-unavailable and
        // must never be masked by PASSED (security review b897bc7d).
        // NOTE: this relies on DSS's signing-time check; a backdated
        // signer-asserted signingTime is the known B1 residual from #96.
        if (validationErrorKeys.contains("BBB_SAV_ISQPSTWSCVR_ANS")) {
            return "expired";
        }
        if (indication == Indication.PASSED || indication == Indication.TOTAL_PASSED) {
            return "valid";
        }
        if (indication == Indication.FAILED || indication == Indication.TOTAL_FAILED) {
            return "invalid";
        }
        // INDETERMINATE with any other sub-indication (constraints, policy, POE):
        // DSS could not conclude offline, so do not claim invalid or valid.
        return "check-unavailable";
    }

    /** WF-04 state + signature_* reason codes per WF-08 section 3. */
    static List<String> reasonCodes(String outcome) {
        return switch (outcome) {
            case "invalid" -> List.of("signature_invalid");
            case "expired" -> List.of("signature_expired");
            case "revoked" -> List.of("signature_revoked");
            case "check-unavailable" -> List.of("signature_check_unavailable");
            case "unverifiable-offline" -> List.of("signature_unverifiable_offline");
            default -> List.of();
        };
    }

    static String wf04State(String outcome) {
        return ("valid".equals(outcome) || "unsigned".equals(outcome)) ? "accepted" : "quarantined";
    }
}
