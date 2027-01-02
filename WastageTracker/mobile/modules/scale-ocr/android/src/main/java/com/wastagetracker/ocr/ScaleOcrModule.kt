
package com.wastagetracker.ocr

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import android.net.Uri
import androidx.exifinterface.media.ExifInterface
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import expo.modules.kotlin.Promise
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class ScaleOcrModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("ScaleOcr")

    AsyncFunction("readDisplay") { uri: String, left: Double, top: Double, width: Double, height: Double, promise: Promise ->
      try {
        require(left >= 0 && top >= 0 && width > 0 && height > 0 && left + width <= 1 && top + height <= 1)

        val path = Uri.parse(uri).path ?: throw IllegalArgumentException("Missing image path")
        val decoded = BitmapFactory.decodeFile(path) ?: throw IllegalArgumentException("Cannot decode photo")

        val rotation = when (ExifInterface(path).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
          ExifInterface.ORIENTATION_ROTATE_90 -> 90f
          ExifInterface.ORIENTATION_ROTATE_180 -> 180f
          ExifInterface.ORIENTATION_ROTATE_270 -> 270f
          else -> 0f
        }

        val img = if (rotation == 0f) decoded else Bitmap.createBitmap(
          decoded, 0, 0, decoded.width, decoded.height,
          Matrix().apply { postRotate(rotation) }, true
        ).also { decoded.recycle() }

        val x = (img.width * left).toInt().coerceIn(0, img.width - 1)
        val y = (img.height * top).toInt().coerceIn(0, img.height - 1)
        val w = (img.width * width).toInt().coerceIn(1, img.width - x)
        val h = (img.height * height).toInt().coerceIn(1, img.height - y)

        val crop = Bitmap.createBitmap(img, x, y, w, h)
        val processed = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)

        val gray = ColorMatrix().apply { setSaturation(0f) }

        val contrast = ColorMatrix(floatArrayOf(
          1.5f, 0f, 0f, 0f, -64f,
          0f, 1.5f, 0f, 0f, -64f,
          0f, 0f, 1.5f, 0f, -64f,
          0f, 0f, 0f, 1f, 0f
        ))

        gray.postConcat(contrast)

        val paint = Paint().apply {
          colorFilter = ColorMatrixColorFilter(gray)
          isFilterBitmap = true
        }

        Canvas(processed).drawBitmap(crop, 0f, 0f, paint)

        if (crop !== img) crop.recycle()
        img.recycle()

        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)

        recognizer.process(InputImage.fromBitmap(processed, 0))
          .addOnSuccessListener { result -> promise.resolve(result.text) }
          .addOnFailureListener { error ->
            promise.reject("OCR_FAILED", "Could not read scale display", error)
          }
          .addOnCompleteListener {
            recognizer.close()
            processed.recycle()
          }

      } catch (error: Exception) {
        promise.reject("OCR_FAILED", "Could not read scale display", error)
      }
    }
  }
}
