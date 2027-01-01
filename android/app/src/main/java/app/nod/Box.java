package app.nod;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;

import java.io.ByteArrayOutputStream;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.ECPoint;
import java.security.spec.ECPublicKeySpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** What is inside an alert is closed by Nod's server and opened only here (RFC 8291, aes128gcm): Google carries it without reading it. */
final class Box {
  private static final int B64 = Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP;
  private static synchronized SharedPreferences keys(Context c) throws Exception {
    SharedPreferences s = c.getSharedPreferences("box", 0); if (s.contains("private")) return s; KeyPairGenerator g = KeyPairGenerator.getInstance("EC"); g.initialize(new ECGenParameterSpec("secp256r1")); KeyPair k = g.generateKeyPair(); byte[] a = new byte[16]; new SecureRandom().nextBytes(a);
    s.edit().putString("private", Base64.encodeToString(k.getPrivate().getEncoded(), B64)).putString("public", Base64.encodeToString(point((ECPublicKey) k.getPublic()), B64)).putString("auth", Base64.encodeToString(a, B64)).commit(); return s;
  }
  static String key(Context c) throws Exception { return keys(c).getString("public", null); }
  static String auth(Context c) throws Exception { return keys(c).getString("auth", null); }
  private static byte[] side(BigInteger n) { byte[] b = n.toByteArray(), o = new byte[32]; int from = Math.max(0, b.length - 32), len = Math.min(32, b.length); System.arraycopy(b, from, o, 32 - len, len); return o; }
  private static byte[] point(ECPublicKey k) { ByteBuffer o = ByteBuffer.allocate(65); o.put((byte) 4).put(side(k.getW().getAffineX())).put(side(k.getW().getAffineY())); return o.array(); }
  private static byte[] mac(byte[] key, byte[]... parts) throws Exception { Mac m = Mac.getInstance("HmacSHA256"); m.init(new SecretKeySpec(key, "HmacSHA256")); for (byte[] p : parts) m.update(p); return m.doFinal(); }

  static byte[] open(Context c, byte[] box) throws Exception {
    SharedPreferences s = keys(c); return open(Base64.decode(s.getString("private", ""), B64), Base64.decode(s.getString("public", ""), B64), Base64.decode(s.getString("auth", ""), B64), box);
  }
  static byte[] open(byte[] priv, byte[] mine, byte[] auth, byte[] box) throws Exception {
    ByteBuffer b = ByteBuffer.wrap(box); byte[] salt = new byte[16]; b.get(salt); int size = b.getInt(); byte[] theirs = new byte[b.get() & 255]; b.get(theirs); KeyFactory f = KeyFactory.getInstance("EC"); java.security.interfaces.ECPrivateKey k = (java.security.interfaces.ECPrivateKey) f.generatePrivate(new PKCS8EncodedKeySpec(priv));
    KeyAgreement a = KeyAgreement.getInstance("ECDH"); a.init(k); a.doPhase(f.generatePublic(new ECPublicKeySpec(new ECPoint(new BigInteger(1, Arrays.copyOfRange(theirs, 1, 33)), new BigInteger(1, Arrays.copyOfRange(theirs, 33, 65))), k.getParams())), true); byte[] one = {1};
    byte[] ikm = mac(mac(auth, a.generateSecret()), "WebPush: info\0".getBytes("US-ASCII"), mine, theirs, one), prk = mac(salt, ikm), cek = Arrays.copyOf(mac(prk, "Content-Encoding: aes128gcm\0".getBytes("US-ASCII"), one), 16), nonce = Arrays.copyOf(mac(prk, "Content-Encoding: nonce\0".getBytes("US-ASCII"), one), 12);
    ByteArrayOutputStream o = new ByteArrayOutputStream(); for (int seq = 0; b.hasRemaining(); seq++) { byte[] part = new byte[Math.min(size, b.remaining())]; b.get(part); byte[] n = nonce.clone(); for (int j = 0; j < 4; j++) n[11 - j] ^= (byte) (seq >>> (8 * j)); Cipher x = Cipher.getInstance("AES/GCM/NoPadding"); x.init(Cipher.DECRYPT_MODE, new SecretKeySpec(cek, "AES"), new GCMParameterSpec(128, n)); byte[] p = x.doFinal(part); int e = p.length - 1; while (e > 0 && p[e] == 0) e--; o.write(p, 0, e); }
    return o.toByteArray();
  }
}
